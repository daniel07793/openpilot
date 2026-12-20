import unittest

from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_near_stop import NearStop


class TestNearStop(unittest.TestCase):
  def setUp(self):
    self.guard = NearStop()
    self.sm = Inputs()
    self.lead = self.sm['radarState'].leadOne
    self.vision = self.sm['modelV2'].leadsV3[0]
    self.lead.vLead = 2.
    self.vision.v[:3] = [2., 1., 0.]
    self.sm['carState'].vEgo = 8.
    self.lead.dRel, self.vision.x[0] = 11.5, 13.02

  def step(self, **kwargs):
    self.sm.tick()
    return self.guard.limit(self.sm, self.sm.now, **{'target': -.8, 'previous': -2., 'stop': False, 'weak_frames': 6,
                                                    'ratio': .74, 'dt': .05, **kwargs})

  def arm(self):
    self.assertEqual([self.step() for _ in range(3)], [-.8] * 3)
    self.assertAlmostEqual(self.step(), -1.4825)

  def test_bounded(self):
    self.arm()
    self.assertEqual(self.step(target=-2.4), -2.4)
    self.assertEqual(self.step(target=.1), .1)

  def test_weak_and_recent(self):
    for _ in range(6):
      self.assertEqual(self.step(weak_frames=5), -.8)
      self.assertEqual(self.step(ratio=.8), -.8)
      self.assertEqual(self.step(ratio=None), -.8)
    self.assertAlmostEqual(self.step(), -1.4825)
    for _ in range(40):
      self.assertAlmostEqual(self.step(weak_frames=0, ratio=None), -1.4825)
    self.assertEqual(self.step(weak_frames=0), -.8)

  def test_stop_or_pedal(self):
    self.arm()
    self.assertEqual(self.step(stop=True), -.8)
    self.arm()
    self.sm['carState'].brakePressed = True
    self.assertEqual(self.step(), -.8)
    self.sm['carState'].brakePressed = False
    self.arm()
    self.sm['carState'].gasPressed = True
    self.assertEqual(self.step(), -.8)

  def test_duplicate_and_switch(self):
    self.arm()
    self.assertEqual(self.guard.limit(self.sm, self.sm.now, -.8, -2., False, 6, .74, .05), -.8)
    self.lead.radarTrackId += 1
    self.arm()
    self.lead.radarTrackId += 1
    self.assertEqual(self.step(), -.8)
    self.sm.valid['carOutput'] = False
    self.assertEqual(self.step(), -.8)

  def test_distance_and_velocity(self):
    self.arm()
    self.vision.v[2] = 2.
    self.assertEqual(self.step(), -.8)
    self.vision.v[2] = 0.
    self.sm['carState'].vEgo = 5.5
    self.assertEqual(self.step(), -.8)
    self.sm['carState'].vEgo = 8.
    self.lead.aLeadK = .3
    self.assertEqual(self.step(), -.8)
