import unittest

import numpy as np

from openpilot.selfdrive.test.longitudinal_maneuvers.custin_stop_gate import (CASES, PLANTS, STARTS, TARGET_GAP, assess_trace,
                                                                            failures, optimistic_distance, stop_outcome)


class TestCustinStopGate(unittest.TestCase):
  @staticmethod
  def complete_grid():
    return [{'case': c, 'lag': lag, 'gain': gain, 'tau': tau, 'bias': bias,
             'start': STARTS[c][0], 'kph': STARTS[c][1], 'gap': STARTS[c][2], 'min_gap': 2.25, 'end_speed': 0., 'status': 'stopped'}
            for c in CASES for lag, gain, tau, bias in PLANTS]

  def test_complete_stops(self):
    rows = self.complete_grid()
    self.assertEqual(len(rows), 288)
    self.assertFalse(failures(rows))
    self.assertEqual(assess_trace(np.array([2., 1.]), np.array([3., 0.])), 'stopped')

  def test_final_gap_band_is_inclusive(self):
    self.assertEqual(TARGET_GAP, 2.25)
    for gap in (2.00, 2.25, 2.50, 3.00):
      self.assertEqual(stop_outcome('stopped', gap, 0.), 'in_range')
      rows = self.complete_grid()
      rows[0]['min_gap'] = gap
      self.assertFalse(failures(rows))
    for gap, label in ((0.11, 'too_close'), (1.99999, 'too_close'), (3.20001, 'too_far'), (4.4, 'too_far')):
      rows = self.complete_grid()
      rows[0]['min_gap'] = gap
      self.assertRegex(failures(rows)[0], label)

  def test_slightly_long_stop_is_counted_separately(self):
    for gap in (3.00001, 3.1, 3.2):
      rows = self.complete_grid()
      rows[0]['min_gap'] = gap
      self.assertEqual(stop_outcome('stopped', gap, 0.), 'slightly_far')
      self.assertFalse(failures(rows))
      for status in ('collision', 'unfinished'):
        rows[0]['status'] = status
        self.assertRegex(failures(rows)[0], status)

  def test_distance_alone_cannot_pass(self):
    for status, gap, speed, label in (('collision', 2.25, 0., 'collision'), ('stopped', 0., 0., 'collision'),
                                     ('unfinished', 2.25, 0., 'unfinished'), ('stopped', 2.25, 1., 'unfinished'),
                                     ('stopped', np.nan, 0., 'invalid'), ('stopped', 2.25, np.nan, 'invalid')):
      self.assertEqual(stop_outcome(status, gap, speed), label)

  def test_touch_and_transient_crossing_fail(self):
    for gap in (0., -0.01):
      self.assertEqual(assess_trace(np.array([2., gap, 1.]), np.array([3., 1., 0.])), 'collision')
      rows = self.complete_grid()
      rows[-1]['min_gap'] = gap
      self.assertTrue(failures(rows))

  def test_unfinished_or_invalid_fails(self):
    self.assertEqual(assess_trace(np.array([1.]), np.array([0.01])), 'unfinished')
    self.assertEqual(assess_trace(np.array([]), np.array([])), 'invalid')
    self.assertEqual(assess_trace(np.array([np.nan]), np.array([0.])), 'invalid')
    for key, value in (('end_speed', 0.01), ('min_gap', np.nan), ('status', 'unfinished')):
      rows = self.complete_grid()
      rows[0][key] = value
      self.assertTrue(failures(rows))

  def test_missing_or_duplicated_plant_fails(self):
    rows = self.complete_grid()
    self.assertTrue(failures(rows[:-1]))
    self.assertTrue(failures(rows + rows[:1]))
    self.assertTrue(failures(rows[1:] + rows[-1:]))

  def test_early_run_cannot_replace_s3(self):
    for field, value in (('start', 445.44), ('gap', 67.5), ('kph', 41.62), ('gap', np.nan), ('start', None)):
      rows = self.complete_grid()
      rows[-1][field] = value
      self.assertTrue(failures(rows))
    rows = self.complete_grid()
    del rows[0]['gap']
    self.assertTrue(failures(rows))

  def test_distance_includes_latency_and_preserves_history(self):
    history = [0.] * 30
    fast = optimistic_distance(6., 0., history, (7, 0.95, 0.15, 0.05))
    slow = optimistic_distance(6., 0., history, (20, 0.95, 0.15, 0.05))
    self.assertGreater(slow, fast)
    self.assertEqual(history, [0.] * 30)
    with self.assertRaises(ValueError):
      optimistic_distance(6., 0., [], PLANTS[0])
