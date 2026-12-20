import unittest
from dataclasses import replace

from openpilot.selfdrive.test.longitudinal_maneuvers.custin_preview import Geometry, Observation, PreviewHistory, RadarPoint, TrackContinuity


def observation(index, **kwargs):
  t = 10. + 0.05 * index
  d = 70. - 0.5 * index
  point = RadarPoint(19, d, 0., -10., 0.)
  return replace(Observation(t, t - 0.02, True, False, 11., -0.7, 3., 0.25, d + 1., 0., 1., (point,)), **kwargs)


LANE = Geometry(-1.6, 1.6, 0.8, 0.7, -1, -1)


class TestPreviewHistory(unittest.TestCase):
  def test_no_lookahead(self):
    history = PreviewHistory()
    for i in range(5):
      self.assertFalse(history.update(observation(i)))
    self.assertEqual(history.update(observation(5)), observation(5).points)
    self.assertFalse(history.update(observation(6, points=())))

  def test_no_duplicate_stale_or_reordered_samples(self):
    for invalid in (observation(4), observation(5, radar_time=10.), observation(5, valid=False), observation(3), observation(9)):
      history = PreviewHistory()
      for i in range(5):
        history.update(observation(i))
      self.assertFalse(history.update(invalid))
      self.assertFalse(history.update(observation(6)))

  def test_next_lane_and_bad_forecasts(self):
    for change in ({'lateral': 3.5}, {'path_y': float('nan')}, {'relative_speed': -4.}, {'track': -1}):
      history = PreviewHistory()
      for i in range(10):
        obs = observation(i)
        self.assertFalse(history.update(replace(obs, points=(replace(obs.points[0], **change),))))

  def test_no_vision_agreement(self):
    for change in ({'probability': 0.1}, {'distance': 20.}, {'lead_speed': 6.}, {'has_lead': True}, {'request': 0.5}):
      history = PreviewHistory()
      for i in range(8):
        self.assertFalse(history.update(observation(i, **change)))

  def test_jump_or_id_replacement(self):
    for change in ({'track': 20}, {'distance': 72.}):
      history = PreviewHistory()
      for i in range(5):
        history.update(observation(i))
      obs = observation(5)
      self.assertFalse(history.update(replace(obs, points=(replace(obs.points[0], **change),))))


class TestTrackContinuity(unittest.TestCase):
  def setUp(self):
    self.tracker = TrackContinuity()
    initial = observation(5)
    self.assertEqual(self.tracker.update(initial, LANE, initial.points), 'path')

  def test_wrong_id_does_not_inherit_evidence(self):
    obs = observation(6)
    other = replace(obs.points[0], track=21)
    self.assertEqual(self.tracker.update(replace(obs, points=(other,)), replace(LANE, primary=21), ()), 'none')
    self.assertEqual(self.tracker.update(observation(7), LANE, ()), 'none')

  def test_loss_and_reappearance(self):
    self.assertEqual(self.tracker.update(observation(6, points=()), LANE, ()), 'none')
    self.assertEqual(self.tracker.update(observation(7), LANE, ()), 'none')

  def test_lead_accelerates_away(self):
    obs = observation(6)
    point = replace(obs.points[0], relative_speed=1.)
    self.assertEqual(self.tracker.update(replace(obs, points=(point,)), LANE, ()), 'none')

  def test_no_path_extrapolation(self):
    obs = observation(6)
    point = replace(obs.points[0], path_y=float('nan'))
    self.assertEqual(self.tracker.update(replace(obs, points=(point,)), replace(LANE, left_prob=0.1), ()), 'none')
    obs = observation(7)
    point = replace(obs.points[0], path_y=float('nan'))
    self.assertEqual(self.tracker.update(replace(obs, points=(point,)), LANE, ()), 'lane')

  def test_weak_lane_and_ambiguous_lateral_match(self):
    tracker = TrackContinuity(require_both_lines=False, check_vision=True)
    initial = observation(5)
    tracker.update(initial, LANE, initial.points)
    weak = replace(LANE, left_prob=0.1, right_prob=0.1)
    for i, y, label in ((6, 3., 'none'), (7, 0., 'vision')):
      obs = observation(i, probability=0.65, lateral=y)
      pt = replace(obs.points[0], path_y=float('nan'))
      self.assertEqual(tracker.update(replace(obs, points=(pt,)), weak, ()), label)

  def test_association_recovers_without_filling_missing_frame(self):
    tracker = TrackContinuity(allow_single_gap=True)
    tracker.update(observation(5), LANE, observation(5).points)
    self.assertEqual(tracker.update(observation(6, points=()), LANE, ()), 'none')
    self.assertEqual(tracker.update(observation(7), LANE, ()), 'path')
    for index in (8, 9):
      self.assertEqual(tracker.update(observation(index, points=()), LANE, ()), 'none')
    self.assertEqual(tracker.update(observation(10), LANE, ()), 'none')

  def test_association_cannot_jump_after_a_gap(self):
    for change in ({'distance': 60.}, {'lateral': 2.}, {'track': 20}):
      tracker = TrackContinuity(allow_single_gap=True)
      tracker.update(observation(5), LANE, observation(5).points)
      tracker.update(observation(6, points=()), LANE, ())
      point = replace(observation(7).points[0], **change)
      self.assertEqual(tracker.update(observation(7, points=(point,)), LANE, ()), 'none')


class TestPreviewWindow(unittest.TestCase):
  def test_qualified_history_still_requires_six_samples(self):
    short, long = PreviewHistory(), PreviewHistory(window=10)
    for i in range(9):
      obs = observation(i, probability=0. if i in (1, 4, 7) else 0.4)
      self.assertFalse(short.update(obs))
      self.assertEqual(bool(long.update(obs)), i == 8)

  def test_window_cannot_extend_after_slow_ticks(self):
    history = PreviewHistory(window=10)
    for i in range(10):
      t = 10. + i * 0.075
      self.assertFalse(history.update(observation(i, time=t, radar_time=t - 0.01, probability=0. if i in (1, 3, 5, 7) else 0.4)))
