import unittest

from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_handoff import ReturnToPID, taper


class TestHandoff(unittest.TestCase):
  def setUp(self):
    self.bridge = ReturnToPID()
    self.sm = Inputs()
    self.lead = self.sm['radarState'].leadOne
    self.vision = self.sm['modelV2'].leadsV3[0]
    self.sm['carState'].vEgo = 2.5
    self.lead.vLead = .3
    self.vision.v[:3] = [.3, .1, 0.]
    self.lead.dRel, self.vision.x[0] = 4., 5.52

  def update(self, edit=False, stop=False, target=-.5, duplicate=False):
    self.sm.tick()
    if duplicate:
      self.sm.logMonoTime['radarState'] -= 50_000_000
    value = self.bridge.apply(self.sm, self.sm.now, target, stop, edit, .05)
    self.sm['controlsState'].longControlState = LongCtrlState.stopping if stop else LongCtrlState.pid
    return value

  def arm(self):
    self.assertEqual(self.update(edit=True), -.5)
    self.assertEqual(self.update(stop=True), -.5)

  def test_taper(self):
    for a in (-.01, 0., .5):
      self.assertEqual(taper(-.4, -1., 2., 10., a, .05), -1.)
    self.assertEqual(taper(-.4, -1., 3.5, 10., -2., .05), -1.)
    self.assertEqual(taper(-.4, -1., 2., 3., -2., .05), -1.)
    self.assertAlmostEqual(taper(-.4, -1., 2., 6., -2., .05), -.9275)
    self.assertTrue(-1. <= taper(-.99, -1., 2., 6., -2., .05) <= -.99)

  def test_pid_return_duration(self):
    self.arm()
    for _ in range(5):
      self.assertAlmostEqual(self.update(), -1.44)
    self.assertEqual(self.update(), -.5)

  def test_stronger_or_positive(self):
    self.arm()
    self.assertEqual(self.update(target=-2.), -2.)
    self.assertEqual(self.update(target=.1), .1)
    self.assertEqual(self.update(), -.5)

  def test_unarmed_and_timeout(self):
    self.update(stop=True)
    self.assertEqual(self.update(), -.5)
    self.arm()
    for _ in range(20):
      self.assertEqual(self.update(stop=True), -.5)
    self.assertEqual(self.update(), -.5)

  def test_tracking(self):
    self.arm()
    self.assertEqual(self.update(duplicate=True), -.5)
    self.arm()
    self.lead.radarTrackId += 1
    self.assertEqual(self.update(), -.5)

  def test_pedals_and_output(self):
    self.arm()
    self.sm['carState'].brakePressed = True
    self.assertEqual(self.update(), -.5)
    self.sm['carState'].brakePressed = False
    self.arm()
    self.sm['carState'].gasPressed = True
    self.assertEqual(self.update(), -.5)
    self.sm['carState'].gasPressed = False
    self.arm()
    self.sm.valid['carOutput'] = False
    self.assertEqual(self.update(), -.5)
