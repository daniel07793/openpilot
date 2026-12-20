import unittest
from unittest.mock import MagicMock, patch

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.selfdrive.controls.lib.custin_brake_observer import BIAS
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_brake_replay import BrakeTrial, CustinBrakeReplayPlanner
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import CustinReplayPlanner
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_response import BodyResponse, BrakeMargin
from openpilot.sunnypilot.selfdrive.controls.lib.stop_hold import StopHold


class TestBodyResponse(unittest.TestCase):
  def setUp(self):
    self.sm = Inputs()
    self.body = BodyResponse()
    self.sm['carState'].aEgo = -1.5 * .67 + BIAS

  def advance(self, n):
    for _ in range(n):
      self.sm.tick()
      self.body.update(self.sm, self.sm.now, False)

  def test_warmup_and_gain(self):
    self.advance(37)
    self.assertIsNone(self.body.ratio)
    self.advance(1)
    assert self.body.ratio is not None
    self.assertAlmostEqual(self.body.ratio, .67)

  def test_weak_excitation(self):
    self.sm['carOutput'].actuatorsOutput.accel = -.4
    self.advance(50)
    self.assertIsNone(self.body.ratio)

  def test_repeated_output_and_brake(self):
    self.advance(40)
    self.sm.tick()
    self.sm.logMonoTime['carOutput'] -= 50_000_000
    self.body.update(self.sm, self.sm.now, False)
    self.assertIsNone(self.body.ratio)
    self.advance(40)
    self.sm['carState'].brakePressed = True
    self.advance(1)
    self.assertIsNone(self.body.ratio)
    self.assertFalse(self.body.commands)

  def test_stale_and_nonfinite(self):
    for key in ['carOutput', 'carState', 'carControl', 'controlsState']:
      self.advance(40)
      self.sm.tick()
      self.sm.logMonoTime[key] -= 100_000_000
      self.body.update(self.sm, self.sm.now, False)
      self.assertFalse(self.body.commands)
    self.sm['carState'].aEgo = float('nan')
    self.advance(40)
    self.assertFalse(self.body.commands)


class TestBrakeMargin(unittest.TestCase):
  def setUp(self):
    self.m = BrakeMargin()
    self.m.body.commands.append(-1.)
    self.m.body.ratio = .65
    self.f = MagicMock(track=29, ego=10., ego_drop=3., model_request=-.5, velocity=(11., 10., 8.))
    self.now = 10_000_000_000

  def tick(self, weak=False, duplicate=False):
    self.now += 50_000_000
    return self.m.update(None if duplicate else self.f, self.now, weak, duplicate, -.2)

  def test_weak_and_reconfirm(self):
    for _ in range(5):
      self.assertEqual(self.tick(), -.2)
    self.assertLess(self.tick(weak=True), -.2)
    self.assertEqual(self.tick(duplicate=True), -.2)
    for _ in range(3):
      self.assertEqual(self.tick(), -.2)
    self.assertLess(self.tick(), -.2)
    self.now += 3_000_000_000
    self.assertEqual(self.tick(), -.2)

  def test_changed_track_or_prediction(self):
    for _ in range(5):
      self.tick(weak=True)
    self.f.track += 1
    for _ in range(5):
      self.assertEqual(self.tick(), -.2)
    self.f.model_request = 0.
    self.assertEqual(self.tick(weak=True), -.2)

  def test_no_response_data(self):
    self.m.body.ratio = None
    for _ in range(5):
      self.assertEqual(self.tick(weak=True), -.2)

  def test_planner_limits_and_no_publication(self):
    for trial in [BrakeTrial.MARGIN, BrakeTrial.TAPER, BrakeTrial.EARLIER]:
      sm = Inputs()
      with patch.object(CustinReplayPlanner, '__init__', return_value=None):
        p = CustinBrakeReplayPlanner(None, None)
      p.stop_hold = StopHold()
      p.trial = trial
      p.dt = .05
      p.v_desired_filter = FirstOrderFilter(13., 2., .05)
      with patch.object(CustinReplayPlanner, 'update'):
        for i in range(55):
          sm.tick()
          sm.logMonoTime['longitudinalPlan'] = sm.now
          p.output_a_target = -.8 if i < 54 else -3.5
          p.output_should_stop = False
          p.update(sm)
          self.assertGreaterEqual(p.output_a_target, -3.5)
          self.assertLessEqual(p.output_a_target, p.baseline)
        self.assertEqual(p.output_a_target, -3.5)
      with self.assertRaises(RuntimeError):
        p.publish(sm, None)
