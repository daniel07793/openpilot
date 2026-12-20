import unittest
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import numpy as np

from openpilot.selfdrive.test.longitudinal_maneuvers.custin_residual import Decay, ResidualTrial, isolated_processor, mpc


class TestResidual(unittest.TestCase):
  def setUp(self):
    self.solver = MagicMock(spec=mpc.LongitudinalMpc, x0=np.array([0., 11., 0.]), integrate_lead=mpc.LongitudinalMpc.integrate_lead)
    self.model = NS(a=[-.3, -.65, -.45, -.2, 0., 0.])
    self.lead = NS(dRel=14.45, vLead=11.9, aLeadK=.95, aLeadTau=1., modelProb=.99, radar=True, present=True)
    self.trials = {arm: ResidualTrial(self.solver, arm) for arm in Decay}

  def run_case(self, arm):
    return self.trials[arm](self.model, self.lead)

  def test_isolated_matches_stock(self):
    expected = mpc.LongitudinalMpc.process_lead(self.solver, self.model, self.lead)
    weights = mpc.RADAR_RESIDUAL_W.copy()
    self.run_case(Decay.SHORT)
    np.testing.assert_array_equal(self.run_case(Decay.STOCK), expected)
    np.testing.assert_array_equal(isolated_processor(mpc.RADAR_RESIDUAL_DECAY_T)(self.solver, self.model, self.lead), expected)
    np.testing.assert_array_equal(mpc.RADAR_RESIDUAL_W, weights)

  def test_optimistic_radar(self):
    stock = self.run_case(Decay.STOCK)
    for arm in (Decay.SHORT, Decay.POSITIVE, Decay.CONFLICT):
      trial = self.run_case(arm)
      np.testing.assert_array_equal(trial[0], stock[0])
      self.assertTrue((trial <= stock).all())
      self.assertLess(trial[5, 1], stock[5, 1])

  def test_radar_braking_and_wrong_model(self):
    self.model.a = [2.] * 6
    self.lead.aLeadK = -5.
    self.lead.dRel = 80.
    stock = self.run_case(Decay.STOCK)
    for arm in (Decay.POSITIVE, Decay.CONFLICT):
      np.testing.assert_array_equal(self.run_case(arm), stock)
    self.assertGreater(self.run_case(Decay.SHORT)[5, 1], stock[5, 1])

  def test_no_radar_or_model(self):
    for attr in ('radar', 'present', 'modelProb'):
      old = getattr(self.lead, attr)
      setattr(self.lead, attr, False)
      for trial in self.trials.values():
        np.testing.assert_array_equal(trial(self.model, self.lead), self.run_case(Decay.STOCK))
      setattr(self.lead, attr, old)
    for trial in self.trials.values():
      self.assertFalse(trial.eligible(None, self.lead))
      self.assertFalse(trial.eligible(self.model, None))

  def test_no_conflict_when_slowdown_withdrawn(self):
    self.model.a[2] = .1
    np.testing.assert_array_equal(self.run_case(Decay.CONFLICT), self.run_case(Decay.STOCK))

  def test_invalid_trial(self):
    with self.assertRaises(ValueError):
      ResidualTrial(self.solver, 'unknown')  # ty: ignore[invalid-argument-type]  # Exercise runtime validation.
