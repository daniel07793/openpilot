from itertools import pairwise

from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.custin_braking import EARLY_FRAMES, EARLY_GAP, EARLY_MAX_DECEL, EARLY_MIN_DECEL, EARLY_RATE, CustinEarlyStop
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA
from openpilot.selfdrive.controls.tests.test_custin_stop_gap import approach, custin


class TestCustinEarlyStop(OpenpilotTestCase):
  def setUp(self):
    self.early = CustinEarlyStop(custin())

  def settle(self, sm, target=-1., frames=60):
    return [self.early.update(sm, target, DT_MDL) for _ in range(frames)]

  def test_asks_for_what_the_stop_needs(self):
    # 12 m/s, without braking for the delay, then a constant deceleration that ends at EARLY_GAP
    out = self.settle(approach(12., 0., 43.))
    needed = 12. ** 2 / (2. * (43. - 12. * 0.65 - EARLY_GAP))
    self.assertEqual(out[:EARLY_FRAMES - 1], [-1.] * (EARLY_FRAMES - 1))
    self.assertAlmostEqual(out[-1], -needed)
    self.assertTrue(all(0. <= a - b <= EARLY_RATE * DT_MDL + 1e-9 for a, b in pairwise(out)))

  def test_leaves_gentle_and_stronger_requests_alone(self):
    self.assertEqual(set(self.settle(approach(11., 0., 69.9))), {-1.})  # needs less than EARLY_MIN_DECEL
    self.assertLess(11. ** 2 / (2. * (69.9 - 11. * 0.65 - EARLY_GAP)), EARLY_MIN_DECEL)
    self.assertEqual(set(self.settle(approach(12., 0., 43.), -2.8)), {-2.8})

  def test_never_brakes_less_and_is_limited(self):
    for v in (0., 1., 2.6, 5., 12., 25.):
      for a in (-3., -1., 0., 1.):
        for gap in (2., 3.1, 5., 15., 45., 80.):
          for target in (-3.5, -2., -0.5, 0., 1.5):
            self.early.reset()
            for out in self.settle(approach(v, a, gap), target, 30):
              self.assertTrue(min(target, -EARLY_MAX_DECEL) - 1e-9 <= out <= target, (v, a, gap, target, out))

  def test_creeping_lead_needs_less(self):
    standing = self.settle(approach(12., 0., 40.))[-1]
    sm = approach(12., 0., 40.)
    sm['radarState'].leadOne.vLead, sm['modelV2'].leadsV3[0].v = 1.5, [1.5]
    self.early.reset()
    self.assertLess(standing, self.settle(sm)[-1])

  def test_any_doubt_returns_the_planner_request_at_once(self):
    changes = {
      "brake": lambda sm: setattr(sm['carState'], 'brakePressed', True),
      "gas": lambda sm: setattr(sm['carState'], 'gasPressed', True),
      "CAN": lambda sm: setattr(sm['carState'], 'canValid', False),
      "slow": lambda sm: setattr(sm['carState'], 'vEgo', 2.),
      "bad acceleration": lambda sm: setattr(sm['carState'], 'aEgo', float('nan')),
      "disengaged": lambda sm: setattr(sm['carControl'], 'longActive', False),
      "gas override": lambda sm: setattr(sm['carControl'].cruiseControl, 'override', True),
      "driver monitoring": lambda sm: setattr(sm['controlsState'], 'forceDecel', True),
      "stopping": lambda sm: setattr(sm['controlsState'], 'longControlState', LongCtrlState.stopping),
      "stale": lambda sm: setattr(sm, 'valid', False),
      "no lead": lambda sm: setattr(sm['radarState'].leadOne, 'present', False),
      "vision lead": lambda sm: setattr(sm['radarState'].leadOne, 'radar', False),
      "other lead": lambda sm: setattr(sm['radarState'].leadOne, 'radarTrackId', 8),
      "unsure lead": lambda sm: setattr(sm['radarState'].leadOne, 'modelProb', 0.4),
      "moving": lambda sm: setattr(sm['radarState'].leadOne, 'vLead', 3.),
      "oncoming": lambda sm: setattr(sm['radarState'].leadOne, 'vLead', -3.),
      "far": lambda sm: setattr(sm['radarState'].leadOne, 'dRel', 75.),
      "camera sees it further away": lambda sm: setattr(sm['modelV2'].leadsV3[0], 'x', [55. + RADAR_TO_CAMERA]),
      "camera sees it moving": lambda sm: setattr(sm['modelV2'].leadsV3[0], 'v', [4.]),
      "camera is not sure": lambda sm: setattr(sm['modelV2'].leadsV3[0], 'prob', 0.4),
      "camera has no lead": lambda sm: setattr(sm['modelV2'], 'leadsV3', []),
    }
    for name, change in changes.items():
      with self.subTest(name):
        self.early.reset()
        sm = approach(12., 0., 43.)
        self.assertLess(self.settle(sm)[-1], -1.5)
        change(sm)
        self.assertEqual(self.settle(sm, frames=1), [-1.])

  def test_only_custin_with_radar_and_openpilot_longitudinal(self):
    for change in ({"carFingerprint": "HYUNDAI_SONATA"}, {"openpilotLongitudinalControl": False}, {"radarUnavailable": True}):
      with self.subTest(change):
        self.early = CustinEarlyStop(custin(**change))
        self.assertEqual(set(self.settle(approach(12., 0., 43.))), {-1.})
