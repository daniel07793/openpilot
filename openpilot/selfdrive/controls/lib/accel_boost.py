import numpy as np
from openpilot.cereal import log
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL

PLAN_GATE = [-0.5, 1.0]  # m/s the plan runs ahead of holding the current speed: no boost at 0.5 behind, full boost at 1 ahead

# Clear road: the model at least holds the current speed but asks for next to no gas, so the set speed may lead.
# The model takes over again as soon as it wants to slow.
CLEAR_PLAN_GATE = [-0.5, 0.0]  # m/s the plan runs ahead of holding the current speed
CLEAR_MODEL_ACCEL_GATE = [-0.1, 0.0]  # m/s^2 the model asks for
CLEAR_SPEED_GATE = [3.0, 6.0]  # m/s, starting off and creeping are left to the model
CLEAR_ACCEL_BP = [0., 10., 25., 40.]  # m/s
CLEAR_ACCEL_V = [0.9, 0.75, 0.55, 0.4]  # m/s^2 the e2e target may be raised to
CLEAR_JERK = 0.8  # m/s^3 the allowance builds up with, it drops at once


def get_accel_boost(personality=log.LongitudinalPersonality.standard):
  # extra accel on top of the model's in m/s^2, the extra fraction of the model's accel when speeding up,
  # and the fraction of CLEAR_ACCEL_V the set speed may lead with on a clear road
  if personality==log.LongitudinalPersonality.relaxed:
    return 0.0, 0.0, 0.0
  elif personality==log.LongitudinalPersonality.standard:
    return 0.15, 0.1, 0.7
  elif personality==log.LongitudinalPersonality.aggressive:
    return 0.3, 0.2, 1.0
  else:
    raise NotImplementedError("Longitudinal personality not supported")


class AccelBoost:
  def __init__(self, dt=DT_MDL):
    self.plan_ahead_filter = FirstOrderFilter(0.0, 0.3, dt, initialized=False)  # smooths 1-3 frame blips in the plan
    self.bias_filter = FirstOrderFilter(0.0, 1.0, dt)  # the bias drops at once when the plan slows and comes back over ~1 s
    self.dt = dt
    self.clear_allowance = 0.0  # m/s^2 on top of the boosted model accel while the road is clear

  def reset(self):
    self.plan_ahead_filter.initialized = False
    self.bias_filter.x = 0.0
    self.clear_allowance = 0.0

  def update(self, sm, output_a_target_e2e, curve_offset):
    bias, gain, clear_scale = get_accel_boost(sm['selfdriveState'].personality)
    pos = sm['modelV2'].position
    # m/s the plan's average speed over the next 10 s (distance / time) runs ahead of the current speed
    plan_ahead = pos.x[-1] / pos.t[-1] - max(sm['carState'].vEgo, 1.0) if len(pos.x) else PLAN_GATE[0]
    self.plan_ahead_filter.update(plan_ahead)
    gate = np.interp(self.plan_ahead_filter.x, PLAN_GATE, [0.0, 1.0]) if curve_offset == 0.0 else 0.0  # clear road ahead, none while slowing for a curve
    self.bias_filter.x = min(self.bias_filter.x, bias * gate)  # drop at once when a slowdown shows up in the plan
    self.bias_filter.update(bias * gate)  # come back slowly once it clears

    gas_boost = gate * gain * max(output_a_target_e2e, 0.0)  # boost gas only while the road ahead is clear, braking is left to the model
    boosted = output_a_target_e2e + gas_boost + self.bias_filter.x

    v_ego = sm['carState'].vEgo
    clear_gate = 0.0  # off for this personality, slowing for a curve or stopping
    if clear_scale > 0.0 and curve_offset == 0.0 and not sm['modelV2'].action.shouldStop:
      clear_gate = (np.interp(self.plan_ahead_filter.x, CLEAR_PLAN_GATE, [0.0, 1.0]) * np.interp(output_a_target_e2e, CLEAR_MODEL_ACCEL_GATE, [0.0, 1.0]) *
                    np.interp(v_ego, CLEAR_SPEED_GATE, [0.0, 1.0]))
    clear_accel = clear_scale * np.interp(v_ego, CLEAR_ACCEL_BP, CLEAR_ACCEL_V)
    target = clear_gate * max(clear_accel - boosted, 0.0)  # never lowers the model's own target
    self.clear_allowance = float(min(target, self.clear_allowance + CLEAR_JERK * self.dt))
    return boosted + self.clear_allowance
