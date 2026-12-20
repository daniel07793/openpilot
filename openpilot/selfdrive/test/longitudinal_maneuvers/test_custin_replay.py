import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest.mock import Mock

import numpy as np

from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import (T_IDXS, CustinReplayPlanner, LeadFrame,
                                                                          LeadHistory, forecast, read_frame)
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_stop import StopProfile


def sample(i, **kwargs):
  t = 1_000_000_000 + i * 50_000_000
  frame = LeadFrame(t, t - 10_000_000, 29, 14., 10., 0.5, 12., 2., -0.4, 0.99, 15.52,
                    (10., 9., 8., 7., 6., 5.), (0., -0.6, -0.5, 0., 0., 0.), 0.5)
  return replace(frame, **kwargs)


def observe(history, i, **kwargs):
  return history.observe(sample(i, **kwargs), 11., 12., -0.3)


class TestLeadHistory(unittest.TestCase):
  def setUp(self):
    self.h = LeadHistory()
    for i in range(3):
      self.assertEqual(observe(self.h, i), (False, 0.))

  def test_fourth_frame(self):
    self.assertEqual(observe(self.h, 3), (True, 0.25))

  def test_new_vehicle_cut_in(self):
    for i in range(3, 6):
      self.assertEqual(observe(self.h, i, track=30), (False, 0.))

  def test_disappears_and_returns(self):
    self.assertEqual(self.h.observe(None, 11., 12., -0.3), (False, 0.))
    self.assertEqual(observe(self.h, 4), (False, 0.))

  def test_track_switch_every_frame(self):
    for i in range(3, 20):
      self.assertEqual(observe(self.h, i, track=i % 2), (False, 0.))

  def test_reaccelerates(self):
    self.assertTrue(observe(self.h, 3)[0])
    self.assertEqual(observe(self.h, 4, velocity=(10., 11., 12., 13., 14., 15.)), (False, 0.))
    self.assertEqual(observe(self.h, 5), (False, 0.))

  def test_wrong_position_or_speed(self):
    self.assertEqual(observe(self.h, 3, position=30.), (False, 0.))
    self.assertFalse(sample(4, speed=15.).matches())

  def test_missing_or_invalid_forecast(self):
    for kw in ({'velocity': ()}, {'accel': ()}, {'sigma': float('nan')}, {'sigma': 0.}, {'sigma': 3.},
               {'probability': 0.5}, {'radar_ns': 0}, {'track': -1}, {'speed': float('inf')}):
      self.assertFalse(sample(3, **kw).matches())

  def test_stale_and_duplicate(self):
    self.assertEqual(observe(self.h, 2), (False, 0.))
    self.assertEqual(observe(self.h, 10), (False, 0.))
    self.assertEqual(observe(self.h, 11, radar_ns=sample(10).radar_ns), (False, 0.))
    self.assertFalse(sample(12, radar_ns=sample(9).radar_ns).matches())

  def test_stationary_and_low_speed(self):
    for i in range(3, 12):
      self.assertEqual(observe(self.h, i, speed=0., velocity=(0.,) * 6), (False, 0.))
      self.assertEqual(observe(self.h, i, ego=2., distance=3.), (False, 0.))

  def test_wheel_disagreement(self):
    self.assertEqual(self.h.observe(sample(3), 11., 10., -0.3), (True, 0.))

  def test_no_correction_if_not_closing(self):
    for i in range(3, 10):
      self.assertEqual(observe(self.h, i, speed=12.)[1], 0.)

  def test_no_braking_intent(self):
    self.assertEqual(self.h.observe(sample(3), 11., 12., 0.4), (False, 0.))

  def test_trajectory_bounds(self):
    base = np.column_stack((14. + 10. * T_IDXS, np.full_like(T_IDXS, 10.)))
    old = base.copy()
    trial = forecast(base, sample(4))
    np.testing.assert_array_equal(base, old)
    np.testing.assert_array_equal(trial[0], base[0])
    self.assertTrue(np.all(trial <= base) and np.all(trial >= 0.))
    self.assertLess(trial[-1, 1], base[-1, 1])
    self.assertTrue(np.all(np.diff(trial[:, 0]) >= 0))
    self.assertIs(forecast(base, sample(4, velocity=())), base)

  def test_disengagement_and_inputs(self):
    sm = Mock()
    sm.all_checks.return_value = True
    sm.logMonoTime = dict.fromkeys(('carState', 'modelV2', 'radarState', 'carControl', 'controlsState'), 1_000_000_000)
    cs = NS(brakePressed=False, gasPressed=False, standstill=False, vEgo=12.)
    cc = NS(longActive=True, cruiseControl=NS(override=False))
    radar = NS(present=True, radar=True, modelProb=0.9, radarTrackId=29, dRel=14., vLead=10., aLeadK=0.5)
    v = NS(t=[0., 2., 4., 6., 8., 10.], x=[15.52], vStd=[0.5] * 6, v=sample(0).velocity, a=sample(0).accel, prob=0.99)
    md = NS(leadsV3=[v], velocity=NS(x=[12.] * 33), action=NS(desiredAcceleration=-0.4))
    messages = {'carState': cs, 'carControl': cc, 'controlsState': NS(forceDecel=False), 'radarState': NS(leadOne=radar), 'modelV2': md}
    sm.__getitem__ = Mock(side_effect=messages.__getitem__)
    self.assertIsNotNone(read_frame(sm, 1_000_000_000))
    for obj, field, value in ((cc, 'longActive', False), (cc.cruiseControl, 'override', True), (cs, 'brakePressed', True),
                              (cs, 'gasPressed', True), (cs, 'standstill', True), (v, 'vStd', []), (v, 't', [0.]),
                              (radar, 'radar', False), (md, 'leadsV3', [])):
      old = getattr(obj, field)
      setattr(obj, field, value)
      self.assertIsNone(read_frame(sm, 1_000_000_000))
      setattr(obj, field, old)
    self.assertIsNone(read_frame(sm, 1_200_000_000))

  def test_replay_only(self):
    with self.assertRaises(ValueError):
      CustinReplayPlanner(NS(carFingerprint="OTHER"), None)
    pm = Mock()
    with self.assertRaises(RuntimeError):
      CustinReplayPlanner.publish(Mock(), None, pm)
    with self.assertRaises(RuntimeError):
      CustinReplayPlanner.publish_longitudinal_plan_sp(Mock(), None, pm)
    pm.send.assert_not_called()


class TestStopProfile(unittest.TestCase):
  def test_uses_median(self):
    stops = np.array([[-0.5] * 5, [-1.] * 5, [-3.] * 5])
    profile = StopProfile.from_stops(stops)
    self.assertEqual(profile.reference(1.), 1.)
    self.assertEqual(profile.reference(0.), 0.)

  def test_invalid_samples(self):
    for samples in (np.zeros((2, 5)), -np.ones((2, 4)), np.full((2, 5), np.nan), -np.ones((1, 5))):
      with self.assertRaises(ValueError):
        StopProfile.from_stops(samples)

  def test_outside_range_or_insufficient_distance(self):
    profile = StopProfile((0.7,) * 5)
    for speed, distance in ((0., 1.), (1., 0.), (1., 0.1), (2., 1.), (float('nan'), 1.)):
      self.assertEqual(profile.blend(1., speed, distance), 1.)

  def test_distance_scaling(self):
    profile = StopProfile((1.,) * 5)
    self.assertLess(profile.blend(0.6, 1., 4.), profile.blend(0.6, 1., 1.))
    self.assertGreaterEqual(profile.blend(1.5, 1., 0.4), 1.25)
