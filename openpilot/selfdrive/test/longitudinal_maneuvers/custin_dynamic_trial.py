"""Offline Custin Dynamic trials. No messaging, CAN or vehicle configuration writes."""
from enum import Enum
from math import isfinite

from opendbc.car.interfaces import ACCEL_MIN
from opendbc.sunnypilot.car.hyundai.longitudinal.controller import LongitudinalController
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.custin_brake_observer import BIAS, GAIN, supports_observer
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_response import BodyResponse


class DynamicTrial(Enum):
  BASE = 'base'
  SHORT = 'short'
  LONG = 'long'
  RAMP = 'ramp'
  DIRECT = 'direct'
  DELAYED = 'delayed'


class RampTrial(LongitudinalController):
  """Compare a fixed application limit with Dynamic, leaving release unchanged."""
  def _calculate_speed_based_jerk_limits(self, velocity, long_control_state):
    upper, lower = super()._calculate_speed_based_jerk_limits(velocity, long_control_state)
    return upper, 3.5 if long_control_state == LongCtrlState.pid else lower


class CustinDynamicTrial:
  """Compare requests immediately before Hyundai tuning, with the stock upper planner."""
  def __init__(self, cp, sp, trial: DynamicTrial):
    dynamic = HyundaiFlagsSP.LONG_TUNING_DYNAMIC
    if (not supports_observer(cp) or not (sp.flags & dynamic) or sp.flags & HyundaiFlagsSP.LONG_TUNING_PREDICTIVE or
        not isinstance(trial, DynamicTrial)):
      raise ValueError('Expected Custin Dynamic recording and a valid trial')
    self.trial = trial
    self.body = BodyResponse()
    self.pending = 0
    self.extra = 0.
    self.residual = 0.

  @property
  def planner_delay(self) -> float:
    return {DynamicTrial.SHORT: .40, DynamicTrial.LONG: .60}.get(self.trial, .50)

  def command(self, sm, now_ns: int, requested: float, stop: bool) -> float:
    if self.trial not in (DynamicTrial.DIRECT, DynamicTrial.DELAYED):
      return requested
    if not 25_000_000 < now_ns - self.body.previous_ns < 75_000_000:
      self.pending = 0
      self.extra = 0.
    self.body.update(sm, now_ns, stop)
    self.residual = 0.
    car = sm['carState']
    if (not self.body.commands or not isfinite(car.vEgo) or car.vEgo <= 2. or not isfinite(requested) or
        not ACCEL_MIN < requested < -.35 or car.aEgo <= requested):
      self.pending = 0
      self.extra = 0.
      return requested

    if self.trial == DynamicTrial.DIRECT:
      self.residual = car.aEgo - requested
    elif len(self.body.samples) == self.body.samples.maxlen:
      # Compare measured response to delayed post-limit commands. No accumulating error integral.
      recent = list(self.body.samples)[-10:]
      if all(GAIN * cmd + BIAS < -.35 for cmd, _ in recent):
        self.residual = sum(a - GAIN * cmd for cmd, a in recent) / len(recent)
    self.pending = self.pending + 1 if self.residual > .15 else 0
    correction = .5 * (self.residual - .15) if self.pending >= 4 else 0.
    self.extra = min(.30, -.25 * requested, requested - ACCEL_MIN, self.extra + .04, max(0., correction))
    return requested - self.extra
