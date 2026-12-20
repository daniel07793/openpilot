import unittest
from types import SimpleNamespace as NS

from opendbc.car.structs import CarParamsSP
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.selfdrive.controls.lib.custin_brake_observer import BIAS, DECAY, GAIN, LAG_FRAMES
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs, vehicle
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_dynamic_trial import CustinDynamicTrial, DynamicTrial, RampTrial


class TestCustinDynamicTrial(unittest.TestCase):
  def setUp(self):
    self.sm = Inputs()
    self.sp = CarParamsSP(flags=HyundaiFlagsSP.LONG_TUNING_DYNAMIC)

  def step(self, trial, request=-1.5, stop=False):
    self.sm.tick()
    return trial.command(self.sm, self.sm.now, request, stop)

  def test_scope(self):
    for flags in (0, HyundaiFlagsSP.LONG_TUNING_PREDICTIVE):
      with self.assertRaises(ValueError):
        CustinDynamicTrial(vehicle(), NS(flags=flags), DynamicTrial.BASE)
    with self.assertRaises(ValueError):
      CustinDynamicTrial(NS(carFingerprint='other'), self.sp, DynamicTrial.BASE)

  def test_ramp_only(self):
    ramp = RampTrial(vehicle(), self.sp)
    self.assertEqual(ramp._calculate_speed_based_jerk_limits(20., LongCtrlState.pid), (2., 3.5))
    self.assertEqual(ramp._calculate_speed_based_jerk_limits(20., LongCtrlState.stopping), (.5, 3.))

  def test_no_feedback_for_delay_or_ramp(self):
    for kind, delay in ((DynamicTrial.BASE, .5), (DynamicTrial.SHORT, .4), (DynamicTrial.LONG, .6), (DynamicTrial.RAMP, .5)):
      trial = CustinDynamicTrial(vehicle(), self.sp, kind)
      self.assertEqual(trial.planner_delay, delay)
      for _ in range(50):
        self.assertEqual(self.step(trial), -1.5)

  def test_normal_lag_is_not_a_deficit(self):
    trial = CustinDynamicTrial(vehicle(), self.sp, DynamicTrial.DELAYED)
    direct = CustinDynamicTrial(vehicle(), self.sp, DynamicTrial.DIRECT)
    history = [0.] * LAG_FRAMES
    filtered = 0.
    triggered = False
    for i in range(100):
      cmd = 0. if i < 40 else -1.5
      filtered = DECAY * filtered + (1. - DECAY) * history.pop(0)
      history.append(cmd)
      self.sm['carState'].aEgo = GAIN * filtered + BIAS
      self.sm['carOutput'].actuatorsOutput.accel = cmd
      self.assertEqual(self.step(trial, cmd), cmd)
      triggered |= direct.command(self.sm, self.sm.now, cmd, False) < cmd
    self.assertTrue(triggered)

  def test_bound_and_exit(self):
    for kind in (DynamicTrial.DIRECT, DynamicTrial.DELAYED):
      trial = CustinDynamicTrial(vehicle(), self.sp, kind)
      self.sm['carState'].brakePressed = False
      for _ in range(60):
        self.step(trial)
      self.assertAlmostEqual(trial.extra, .3)
      self.assertGreaterEqual(self.step(trial, -3.49), -3.5)
      self.assertEqual(self.step(trial, stop=True), -1.5)
      self.assertEqual(trial.extra, 0.)
      self.sm['carState'].brakePressed = True
      self.assertEqual(self.step(trial), -1.5)

  def test_data_gap_and_lost_output(self):
    direct = CustinDynamicTrial(vehicle(), self.sp, DynamicTrial.DIRECT)
    for _ in range(10):
      self.step(direct)
    self.assertGreater(direct.extra, 0.)
    self.sm.now += 100_000_000
    self.assertEqual(self.step(direct), -1.5)
    self.sm.valid['carOutput'] = False
    for _ in range(6):
      self.assertEqual(self.step(direct), -1.5)
