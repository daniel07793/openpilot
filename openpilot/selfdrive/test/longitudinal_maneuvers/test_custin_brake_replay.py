import unittest
from unittest.mock import patch

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_brake_replay import BrakeTrial, CustinBrakeReplayPlanner
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import CustinReplayPlanner
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import StopHold


class TestBrakeReplay(unittest.TestCase):
  def setUp(self):
    with patch.object(CustinReplayPlanner, '__init__', return_value=None):
      self.p = CustinBrakeReplayPlanner(None, None)
    self.p.dt = .05
    self.p.stop_hold = StopHold()
    self.p.trial = BrakeTrial.RECHECK
    self.p.v_desired_filter = FirstOrderFilter(13., 2., .05)
    self.sm = Inputs()

  def step(self, duplicate=False, plan=-.8, stop=False):
    self.sm.tick()
    self.sm.logMonoTime['longitudinalPlan'] = self.sm.now
    if duplicate:
      self.sm.logMonoTime['radarState'] -= 50_000_000
    self.p.output_a_target = plan
    self.p.output_should_stop = stop
    initial = self.p.v_desired_filter.x
    with patch.object(CustinReplayPlanner, 'update'):
      self.p.update(self.sm)
    target = self.p.output_a_target
    self.assertLessEqual(target, plan)
    self.assertAlmostEqual(self.p.v_desired_filter.x, initial + (target - plan)*.025)
    return target

  def prime(self):
    for _ in range(45):
      self.step()
    self.assertGreater(self.p.remaining, 0.)

  def test_no_publish(self):
    for method in (self.p.publish, self.p.publish_longitudinal_plan_sp):
      with self.assertRaises(RuntimeError):
        method(self.sm, None)

  def test_stock_is_default(self):
    with patch.object(CustinReplayPlanner, '__init__', return_value=None):
      self.assertEqual(CustinBrakeReplayPlanner(None, None).trial, BrakeTrial.STOCK)
    self.p.trial = BrakeTrial.STOCK
    for _ in range(50):
      self.assertEqual(self.step(), -.8)

  def test_must_reconfirm(self):
    self.prime()
    self.assertEqual(self.step(duplicate=True), -.8)
    self.assertGreater(self.p.remaining, 0.)
    self.assertFalse(self.p.confirmed)
    for _ in range(3):
      self.assertEqual(self.step(), -.8)
    self.assertLess(self.step(), -1.5)
    self.assertTrue(self.p.confirmed)

  def test_changed_track_after_duplicate(self):
    self.prime()
    self.step(duplicate=True)
    self.sm['radarState'].leadOne.radarTrackId += 1
    self.assertEqual(self.step(), -.8)
    self.assertEqual(self.p.remaining, 0.)

  def test_stop_and_override(self):
    self.prime()
    self.assertEqual(self.step(duplicate=True, stop=True), -.8)
    self.assertEqual(self.p.remaining, 0.)
    self.prime()
    self.sm['carState'].brakePressed = True
    self.assertEqual(self.step(duplicate=True), -.8)
    self.assertEqual(self.p.remaining, 0.)

  def test_no_sustained_drop(self):
    self.sm['modelV2'].leadsV3[0].v[1] = 9.1
    for _ in range(50):
      self.assertEqual(self.step(), -.8)
    self.assertFalse(self.p.confirmed)

  def test_invalid_feedback(self):
    self.prime()
    self.sm['carState'].aEgo = float('nan')
    self.assertEqual(self.step(duplicate=True), -.8)
    self.assertEqual(self.p.remaining, 0.)
    self.assertEqual(self.step(plan=-3.5), -3.5)
