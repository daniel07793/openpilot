import unittest
from unittest.mock import patch

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_release import ReleasePlanner, ReleaseTrial
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import CustinReplayPlanner
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import StopHold


class TestRelease(unittest.TestCase):
  def setUp(self):
    with patch.object(CustinReplayPlanner, '__init__', return_value=None):
      self.p = ReleasePlanner(None, None)
    self.initial = float("nan")
    self.p.dt = .05
    self.p.output_a_target = -1.
    self.p.stop_hold = StopHold()
    self.p.v_desired_filter = FirstOrderFilter(12., 2., .05)
    self.sm = Inputs()
    self.sm['carState'].vEgoRaw = 13.

  def step(self, target=-.4, stop=False):
    self.sm.tick()
    self.sm.logMonoTime['longitudinalPlan'] = self.sm.now
    p = self.p
    p.output_a_target = -1.
    v = p.v_desired_filter.x

    def solve(sm, personality):
      self.initial = p.v_desired_filter.x

    def update(sm):
      p._update_mpc(sm, None)
      self.assertEqual(p.v_desired_filter.x, v)
      p.output_a_target = target
      p.output_should_stop = stop

    with patch.object(CustinReplayPlanner, 'update', side_effect=update), patch.object(CustinReplayPlanner, '_update_mpc', side_effect=solve):
      p.update(self.sm)
    self.assertLessEqual(p.output_a_target, target)
    self.assertAlmostEqual(p.v_desired_filter.x, v + .025 * (p.output_a_target - target))
    return p.output_a_target

  def test_stock(self):
    self.assertEqual(self.p.arm, ReleaseTrial.STOCK)
    for _ in range(5):
      self.assertEqual(self.step(), -.4)
      self.assertEqual(self.initial, 12.)
    for method in (self.p.publish, self.p.publish_longitudinal_plan_sp):
      with self.assertRaises(RuntimeError):
        method(self.sm, None)

  def test_only_solver_sees_measured(self):
    self.p.arm = ReleaseTrial.MEASURED
    self.assertEqual(self.step(), -.4)
    self.assertEqual(self.initial, 13.)
    self.assertEqual(self.p.filtered, 12.)

  def test_restore_after_failure(self):
    self.p.arm = ReleaseTrial.MEASURED
    with patch.object(CustinReplayPlanner, '_update_mpc', side_effect=RuntimeError), self.assertRaises(RuntimeError):
      self.p._update_mpc(self.sm, None)
    self.assertEqual(self.p.v_desired_filter.x, 12.)

  def test_speed_guard(self):
    self.p.arm = ReleaseTrial.SPEED
    for _ in range(3):
      self.step()
      self.assertEqual(self.initial, 12.)
    self.step()
    self.assertEqual(self.initial, 12.5)
    self.sm['carState'].vEgoRaw = 14.
    self.step()
    self.assertEqual(self.initial, 12.)

  def test_release_guard(self):
    self.p.arm = ReleaseTrial.RELEASE
    for _ in range(3):
      self.assertEqual(self.step(), -.4)
    self.assertAlmostEqual(self.step(), -.9825)
    self.sm['carOutput'].actuatorsOutput.accel = -.6
    self.assertAlmostEqual(self.step(), -.5825)
    self.assertEqual(self.step(-1.5), -1.5)
    self.assertEqual(self.step(.1), .1)
    self.assertEqual(self.step(stop=True), -.4)

  def test_pedal_reset(self):
    self.p.arm = ReleaseTrial.BOTH
    for _ in range(4):
      self.step()
    self.assertGreater(self.p.release_extra, 0.)
    self.sm['carState'].brakePressed = True
    self.assertEqual(self.step(), -.4)
    self.assertEqual(self.p.correction, 0.)
    self.assertEqual(self.p.release_extra, 0.)

  def test_only_excess_error(self):
    self.p.arm = ReleaseTrial.LIMIT_HALF
    self.step()
    self.assertEqual(self.initial, 12.5)
    self.p.arm = ReleaseTrial.LIMIT_ONE
    self.step()
    self.assertEqual(self.initial, 12.)
    self.p.v_desired_filter.x = 11.
    self.step()
    self.assertEqual(self.initial, 12.)

  def test_limit_requires_valid_input(self):
    self.p.arm = ReleaseTrial.LIMIT_HALF
    self.sm['carState'].vEgoRaw = 11.
    self.step()
    self.assertEqual(self.initial, 12.)
    self.sm['carState'].vEgoRaw = 13.
    self.sm['radarState'].leadOne.radar = False
    self.step()
    self.assertEqual(self.initial, 12.)
    self.sm['radarState'].leadOne.radar = True
    self.sm['carState'].gasPressed = True
    self.step()
    self.assertEqual(self.initial, 12.)

  def test_trial_matrix(self):
    self.assertEqual(len(ReleaseTrial), 16)
    self.assertEqual(sum(a.measured for a in ReleaseTrial), 4)
    self.assertEqual(sum(a.release for a in ReleaseTrial), 8)
    self.assertEqual(sum(a.taper for a in ReleaseTrial), 10)
    with patch.object(self.p, 'arm', None), self.assertRaises(ValueError):
      self.p.update(self.sm)
