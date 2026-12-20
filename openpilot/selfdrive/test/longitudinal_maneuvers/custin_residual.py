"""Offline sensitivity experiment on the upstream lead acceleration residual."""
from enum import Enum
from types import FunctionType

import numpy as np

from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib import long_mpc as mpc


class Decay(Enum):
  STOCK = 'base'
  SHORT = 'short'
  POSITIVE = 'positive'
  CONFLICT = 'conflict'


def isolated_processor(decay: float):
  """Run the exact production function against a private copy of its constants."""
  fn = mpc.LongitudinalMpc.process_lead
  weights = np.exp(-mpc.T_IDXS / decay)
  weights.setflags(write=False)
  if 'RADAR_RESIDUAL_W' not in fn.__code__.co_names:
    raise RuntimeError("The upstream residual implementation changed")
  return FunctionType(fn.__code__, {**fn.__globals__, 'RADAR_RESIDUAL_W': weights}, fn.__name__, fn.__defaults__, fn.__closure__)


short_processor = isolated_processor(.50)


class ResidualTrial:
  """Test harness only. Each instance is local to one replay solver."""
  def __init__(self, solver, arm: Decay):
    if not isinstance(arm, Decay):
      raise ValueError("Expected a decay trial")
    self.solver = solver
    self.arm = arm
    self.changes = 0

  def eligible(self, model, lead) -> bool:
    if (self.arm == Decay.STOCK or lead is None or not lead.present or not lead.radar or
        not lead.modelProb > .5 or model is None or len(model.a) != len(mpc.ModelConstants.LEAD_T_IDXS)):
      return False
    if self.arm == Decay.SHORT:
      return True
    residual = np.clip(lead.aLeadK, -10., 5.) - np.clip(model.a[0], -10., mpc.CLIP_MODEL_LEAD_ACCEL)
    if self.arm == Decay.POSITIVE:
      return bool(residual > 0.)
    # Require disagreement in direction at the present time and sustained slowing at 2 and 4 s.
    return (lead.vLead > 2. and lead.aLeadK > .1 and model.a[0] < 0. and
            model.a[1] < -.25 and model.a[2] < -.25 and residual > .3)

  def __call__(self, model, lead):
    if self.eligible(model, lead):
      self.changes += 1
      return short_processor(self.solver, model, lead)
    return mpc.LongitudinalMpc.process_lead(self.solver, model, lead)
