from openpilot.cereal import log
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import (get_T_FOLLOW, get_safe_obstacle_distance, get_stopped_equivalence_factor,
                                                                           STOP_DISTANCE)

Personality = log.LongitudinalPersonality


class TestFollowTimes(OpenpilotTestCase):
  def test_follow_times(self):
    assert get_T_FOLLOW(Personality.relaxed) == 1.45
    assert get_T_FOLLOW(Personality.standard) == 1.25
    assert get_T_FOLLOW(Personality.aggressive) == 1.1
    assert get_T_FOLLOW() == get_T_FOLLOW(Personality.standard)

  def test_every_personality_has_its_own(self):
    times = [get_T_FOLLOW(p) for p in Personality.schema.enumerants.values()]
    assert len(set(times)) == len(times)
    assert min(times) >= 1.0

  def test_unknown_personality(self):
    with self.assertRaises(NotImplementedError):
      get_T_FOLLOW(99)

  def test_steady_following_distance(self):
    # behind a lead at the same speed the gap is the follow time plus the stopping gap
    for v in (10.0, 20.0, 30.0):
      gaps = []
      for personality in (Personality.aggressive, Personality.standard, Personality.relaxed):
        gap = get_safe_obstacle_distance(v, get_T_FOLLOW(personality)) - get_stopped_equivalence_factor(v)
        self.assertAlmostEqual(gap, get_T_FOLLOW(personality) * v + STOP_DISTANCE)
        gaps.append(gap)
      assert gaps == sorted(gaps)
      assert gaps[0] >= 1.0 * v
