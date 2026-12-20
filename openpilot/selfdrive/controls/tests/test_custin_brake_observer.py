import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

from opendbc.car.hyundai.values import CAR
from openpilot.selfdrive.controls import plannerd
from openpilot.selfdrive.controls.lib.custin_brake_observer import CustinBrakeObserver, supports_observer
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState


class Inputs(dict):
  def __init__(self):
    vision = NS(t=[0., 2., 4., 6., 8., 10.], v=[11., 10., 9., 11., 11., 11.], a=[-.2, -.5, -.5, 0., 0., 0.],
                vStd=[.5]*6, prob=.99, x=[18.52])
    super().__init__(
      carControl=NS(longActive=True, cruiseControl=NS(override=False)),
      carState=NS(vEgo=13., aEgo=-.3, brakePressed=False, gasPressed=False, standstill=False),
      controlsState=NS(forceDecel=False, longControlState=LongCtrlState.pid),
      radarState=NS(leadOne=NS(present=True, radar=True, modelProb=.95, radarTrackId=3, dRel=17., vLead=11., aLeadK=-.3)),
      modelV2=NS(leadsV3=[vision], velocity=NS(x=[13.] + [10.]*32), action=NS(desiredAcceleration=-.8)),
      carOutput=NS(actuatorsOutput=NS(accel=-1.5)))
    self.valid = dict.fromkeys(self, True)
    self.now = 1_000_000_000
    self.tick()

  def tick(self):
    self.now += 50_000_000
    self.logMonoTime = dict.fromkeys(self, self.now)

  def all_checks(self, service_list):
    return all(self.valid[k] for k in service_list)


def vehicle():
  return NS(carFingerprint=CAR.HYUNDAI_CUSTIN_1ST_GEN, brand="hyundai", openpilotLongitudinalControl=True, radarUnavailable=False)


class TestBrakeObserver(unittest.TestCase):
  def setUp(self):
    self.obs = CustinBrakeObserver()
    self.sm = Inputs()

  def step(self, plan=-.8, should_stop=False):
    self.sm.tick()
    return self.obs.update(self.sm, self.sm.now, plan, should_stop)

  def test_vehicle(self):
    self.assertTrue(supports_observer(vehicle()))
    for field, value in [('carFingerprint', 'other'), ('openpilotLongitudinalControl', False), ('radarUnavailable', True)]:
      cp = vehicle()
      setattr(cp, field, value)
      self.assertFalse(supports_observer(cp))

  def test_prediction_before_response(self):
    self.assertEqual([self.step() for _ in range(3)], [None]*3)
    result = self.step()
    self.assertAlmostEqual(result.preview_accel, -.875)
    self.assertEqual(result.lead_drop_6s, 0.)
    self.assertIsNone(result.shortfall)
    self.assertEqual(result.response_extra, 0.)
    for _ in range(40):
      result = self.step()
    self.assertGreater(result.shortfall, .2)
    self.assertAlmostEqual(result.response_extra, .4)
    self.assertEqual(self.sm['carOutput'].actuatorsOutput.accel, -1.5)
    self.assertIsNone(self.step(plan=-3.5))

  def test_no_compensation_when_deceleration_sufficient(self):
    self.sm['carState'].aEgo = -1.5
    for _ in range(50):
      result = self.step()
    self.assertLess(result.shortfall, 0.)
    self.assertEqual(result.response_extra, 0.)

  def test_disengagement_and_bad_data(self):
    for path, value in [('carControl.longActive', False), ('carControl.cruiseControl.override', True),
                        ('carState.gasPressed', True), ('carState.brakePressed', True), ('carState.standstill', True),
                        ('controlsState.forceDecel', True), ('controlsState.longControlState', LongCtrlState.off),
                        ('carOutput.actuatorsOutput.accel', float('nan')), ('carState.aEgo', float('nan')),
                        ('radarState.leadOne.radarTrackId', 999), ('radarState.leadOne.vLead', 0.)]:
      with self.subTest(path=path):
        self.sm = Inputs()
        for _ in range(5):
          result = self.step()
        self.assertIsNotNone(result)
        keys = path.split('.')
        obj = self.sm[keys[0]]
        for key in keys[1:-1]:
          obj = getattr(obj, key)
        setattr(obj, keys[-1], value)
        self.assertIsNone(self.step())
        self.assertIsNone(self.obs.last)

  def test_stale_missing_or_repeated(self):
    for key in Inputs():
      with self.subTest(key=key):
        self.sm = Inputs()
        for _ in range(4):
          self.step()
        self.sm.tick()
        self.sm.logMonoTime[key] -= 100_000_000
        self.assertIsNone(self.obs.update(self.sm, self.sm.now, -.8, False))
        self.assertIsNone(self.obs.last)
    for _ in range(4):
      self.step()
    self.assertIsNone(self.obs.update(self.sm, self.sm.now, -.8, False))
    self.assertIsNone(self.obs.last)
    self.assertIsNone(self.step(should_stop=True))
    self.sm.valid['carOutput'] = False
    self.assertIsNone(self.step())
    del self.sm['carOutput']
    self.assertIsNone(self.step())
    self.assertIsNone(self.obs.last)

  def run_daemon(self, events):
    order = []
    messaging, planner_cls, observer_cls = MagicMock(), MagicMock(), MagicMock()
    with patch.multiple(plannerd, config_realtime_process=MagicMock(), Params=MagicMock(), get_gps_location_service=lambda _: 'gpsLocation',
                        LaneDepartureWarning=MagicMock(), messaging=messaging, LongitudinalPlanner=planner_cls,
                        CustinBrakeObserver=observer_cls, cloudlog=MagicMock()):
      messaging.log_from_bytes.side_effect = [vehicle(), NS()]
      sm = messaging.SubMaster.return_value
      sm.update.side_effect = [None]*len(events) + [StopIteration]
      sm.updated = {'modelV2': True}
      planner = planner_cls.return_value
      planner.publish.side_effect = lambda *_: order.append('plan')
      messaging.PubMaster.return_value.send.side_effect = lambda name, _: order.append(name)
      observer = observer_cls.return_value

      def observe(*args):
        order.append('observe')
        event = events.pop(0)
        if isinstance(event, Exception):
          raise event
        return event

      observer.update.side_effect = observe
      with self.assertRaises(StopIteration):
        plannerd.main()
      for key in ('ignore_valid', 'ignore_avg_freq', 'ignore_alive'):
        self.assertTrue('carOutput' in messaging.SubMaster.call_args.kwargs[key], key)
      return order, plannerd.cloudlog

  def test_exception_disables_only_diagnostics(self):
    order, log = self.run_daemon([RuntimeError(), None])
    self.assertEqual(order, ['plan', 'driverAssistance', 'observe', 'plan', 'driverAssistance'])
    log.exception.assert_called_once()

  def test_short_response_event_logged_during_preview(self):
    for _ in range(4):
      first = self.step()
    second = replace(first, model_ns=first.model_ns + 50_000_000)
    third = replace(first, model_ns=first.model_ns + 100_000_000, response_extra=.04)
    order, log = self.run_daemon([first, second, third])
    self.assertEqual(order, ['plan', 'driverAssistance', 'observe']*3)
    self.assertEqual([call.kwargs['response_extra'] for call in log.event.call_args_list], [0., .04])
