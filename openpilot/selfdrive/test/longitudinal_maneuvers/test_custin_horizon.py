import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_horizon import HorizonPlanner, HorizonTrial
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import CustinReplayPlanner
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import StopHold


class TestHorizon(unittest.TestCase):
  def setUp(self):
    with patch.object(CustinReplayPlanner, '__init__', return_value=None):
      self.p = HorizonPlanner(None, None)
    self.p.dt = .05
    self.p.stop_hold = StopHold()
    self.p.v_desired_filter = FirstOrderFilter(13., 2., .05)
    self.p.mpc = MagicMock(params=np.array([[0., 0., 0., 0., 1.1]]))
    self.sm = Inputs()

  def step(self, plan=-.6, stop=False, duplicate=False):
    self.sm.tick()
    self.sm.logMonoTime['longitudinalPlan'] = self.sm.now
    if duplicate:
      self.sm.logMonoTime['radarState'] -= 50_000_000
    self.p.output_a_target = plan
    self.p.output_should_stop = stop
    v = self.p.v_desired_filter.x
    with patch.object(CustinReplayPlanner, 'update'):
      self.p.update(self.sm)
    a = self.p.output_a_target
    self.assertLessEqual(a, plan)
    self.assertAlmostEqual(self.p.v_desired_filter.x, v + (a - plan) * .025)
    return a

  def prime(self):
    self.p.arm = HorizonTrial.HORIZON
    for _ in range(3):
      self.assertEqual(self.step(), -.6)
    self.assertLess(self.step(), -.6)

  def test_default_and_no_publish(self):
    self.assertEqual(self.p.arm, HorizonTrial.BASE)
    for _ in range(8):
      self.assertEqual(self.step(), -.6)
    for method in (self.p.publish, self.p.publish_longitudinal_plan_sp):
      with self.assertRaises(RuntimeError):
        method(self.sm, None)

  def test_vision_only_reset(self):
    self.prime()
    self.sm['radarState'].leadOne.radar = False
    self.assertEqual(self.step(), -.6)
    self.sm['radarState'].leadOne.radar = True
    self.prime()

  def test_duplicate_and_new_track(self):
    self.prime()
    self.assertEqual(self.step(duplicate=True), -.6)
    self.prime()
    self.sm['radarState'].leadOne.radarTrackId += 1
    self.assertEqual(self.step(), -.6)  # Discard the track transition itself.
    self.prime()

  def test_pedal_and_stop(self):
    self.prime()
    self.assertEqual(self.step(stop=True), -.6)
    self.assertEqual(self.step(), -.6)  # StopHold debounces the first release frame.
    self.prime()
    self.sm['carState'].brakePressed = True
    self.assertEqual(self.step(), -.6)

  def test_preserve_stronger_request(self):
    self.prime()
    self.assertEqual(self.step(plan=-3.), -3.)
    self.assertEqual(self.step(plan=.2), .2)

  def test_withdrawn_forecast(self):
    self.prime()
    self.sm['modelV2'].leadsV3[0].v[2] = 11.
    self.assertEqual(self.step(), -.6)

  def test_combined_integration(self):
    self.p.arm = HorizonTrial.COMBINED
    for _ in range(55):
      self.assertGreaterEqual(self.step(), -3.5)
