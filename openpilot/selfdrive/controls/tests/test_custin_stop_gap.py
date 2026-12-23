from itertools import pairwise
from types import SimpleNamespace as NS

from opendbc.car.hyundai.values import CAR
from opendbc.car.structs import car
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.custin_braking import EASE_MAX, EASE_RATE, STOP_GAP, CustinStopGap
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA


class Messages(dict):
  valid = True

  def all_checks(self, _):
    return self.valid


def custin(**kwargs):
  return NS(**{"carFingerprint": CAR.HYUNDAI_CUSTIN_1ST_GEN, "openpilotLongitudinalControl": True, "radarUnavailable": False, **kwargs})


def approach(v=3., a=-1.5, gap=7.):
  return Messages(
    carState=NS(vEgo=v, aEgo=a, canValid=True, gearShifter=car.CarState.GearShifter.drive, brakePressed=False, gasPressed=False, standstill=False, vCruise=50.),
    carControl=NS(longActive=True, cruiseControl=NS(override=False)),
    controlsState=NS(longControlState=LongCtrlState.pid, forceDecel=False),
    radarState=NS(leadOne=NS(present=True, radar=True, radarTrackId=7, modelProb=0.95, vLead=0., dRel=gap)),
    modelV2=NS(leadsV3=[NS(prob=0.95, x=[gap + RADAR_TO_CAMERA], v=[0.])]))


class TestCustinStopGap(OpenpilotTestCase):
  def setUp(self):
    self.stop = CustinStopGap(custin())

  def settle(self, sm, target=-1.5, frames=60, mpc=None, e2e=None, fcw=False):
    mpc, e2e = target if mpc is None else mpc, target if e2e is None else e2e
    return [self.stop.update(sm, target, mpc, e2e, fcw, DT_MDL) for _ in range(frames)]

  def test_eases_a_stop_that_would_end_too_far_away(self):
    out = self.settle(approach())
    self.assertEqual(out[:9], [-1.5] * 9)
    self.assertAlmostEqual(out[-1], -1.5 + EASE_MAX)
    self.assertTrue(all(0. <= b - a <= EASE_RATE * DT_MDL + 1e-9 for a, b in pairwise(out)))

  def test_leaves_a_stop_at_the_wanted_gap_alone(self):
    # 3 m/s with 1.5 m/s^2 needs 3 m
    for gap in (STOP_GAP - 0.5, STOP_GAP + 0.2, STOP_GAP + 2.5):
      with self.subTest(gap=gap):
        self.assertEqual(set(self.settle(approach(gap=gap))), {-1.5})

  def test_never_brakes_harder_or_lets_go(self):
    for v in (0., 0.2, 1., 2., 4., 6.):
      for a in (-3., -1.5, 0.):
        for gap in (2., 3., 5., 8., 12.):
          for target in (-3.5, -1.5, -0.5, -0.1, 0.5):
            self.stop.reset()
            for out in self.settle(approach(v, a, gap), target, 40):
              self.assertTrue(target <= out <= max(target, -0.2), (v, a, gap, target, out))

  def test_eases_smoothly_until_standstill(self):
    sm, out, v = approach(1.5, -0.8, 5.), [], 1.5
    while v > 0.:
      sm['carState'].vEgo = v
      out += self.settle(sm, -0.8, 1)
      v -= 0.02
    self.assertGreater(out[-1], -0.4)
    self.assertLess(max(abs(b - a) for a, b in pairwise(out)), 0.05)
    sm['carState'].standstill = True
    self.assertEqual(self.settle(sm, -0.8, 1), [-0.8])

  def test_any_doubt_returns_the_planner_request_at_once(self):
    changes = {
      "brake": lambda sm: setattr(sm['carState'], 'brakePressed', True),
      "gas": lambda sm: setattr(sm['carState'], 'gasPressed', True),
      "CAN": lambda sm: setattr(sm['carState'], 'canValid', False),
      "faster": lambda sm: setattr(sm['carState'], 'vEgo', 8.),
      "disengaged": lambda sm: setattr(sm['carControl'], 'longActive', False),
      "driver monitoring": lambda sm: setattr(sm['controlsState'], 'forceDecel', True),
      "stopping": lambda sm: setattr(sm['controlsState'], 'longControlState', LongCtrlState.stopping),
      "stale": lambda sm: setattr(sm, 'valid', False),
      "no lead": lambda sm: setattr(sm['radarState'].leadOne, 'present', False),
      "vision lead": lambda sm: setattr(sm['radarState'].leadOne, 'radar', False),
      "other lead": lambda sm: setattr(sm['radarState'].leadOne, 'radarTrackId', 8),
      "unsure lead": lambda sm: setattr(sm['radarState'].leadOne, 'modelProb', 0.5),
      "rolling back": lambda sm: setattr(sm['radarState'].leadOne, 'vLead', -1.),
      "near": lambda sm: setattr(sm['radarState'].leadOne, 'dRel', 2.4),
      "camera sees it nearer": lambda sm: setattr(sm['modelV2'].leadsV3[0], 'x', [4. + RADAR_TO_CAMERA]),
      "camera sees it moving": lambda sm: setattr(sm['modelV2'].leadsV3[0], 'v', [3.]),
      "camera has no lead": lambda sm: setattr(sm['modelV2'], 'leadsV3', []),
    }
    for name, change in changes.items():
      with self.subTest(name):
        self.stop.reset()
        sm = approach()
        self.assertGreater(self.settle(sm)[-1], -1.5)
        change(sm)
        self.assertEqual(self.settle(sm, frames=1), [-1.5])

  def test_model_braking_for_something_else_is_kept(self):
    sm = approach()
    self.assertGreater(self.settle(sm)[-1], -1.5)
    self.assertEqual(self.settle(sm, -2.5, 1, mpc=-1.5, e2e=-2.5), [-2.5])
    self.assertEqual(self.settle(sm, -1.5, 1, fcw=True), [-1.5])
    # the set speed asks for more than the lead and the model do
    self.assertEqual(self.settle(sm, -1.5, 40, mpc=-1., e2e=-1.)[-1], -1.5)

  def test_only_custin_with_radar_and_openpilot_longitudinal(self):
    for change in ({"carFingerprint": "HYUNDAI_SONATA"}, {"openpilotLongitudinalControl": False}, {"radarUnavailable": True}):
      with self.subTest(change):
        self.stop = CustinStopGap(custin(**change))
        self.assertEqual(set(self.settle(approach())), {-1.5})
