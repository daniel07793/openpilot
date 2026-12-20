"""Read-only Custin planner comparisons for recorded moving leads."""
from enum import Enum
from math import isfinite

from opendbc.car.interfaces import ACCEL_MIN
from openpilot.selfdrive.controls.lib.custin_brake_observer import GAIN
from openpilot.selfdrive.controls.lib.custin_lead import LeadFrame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import COMFORT_BRAKE, STOP_DISTANCE
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_brake_replay import BrakeTrial, CustinBrakeReplayPlanner


class HorizonTrial(Enum):
  BASE = 'base'
  FUSION = 'fusion'
  HORIZON = 'horizon'
  BOTH = 'both'
  TAPER = 'taper'
  COMBINED = 'combined'


class SustainedLead:
  def __init__(self):
    self.last: LeadFrame | None = None
    self.count = 0

  def update(self, f: LeadFrame | None) -> bool:
    last = self.last
    self.last = None
    if (f is None or not f.matches() or f.speed <= 2. or f.ego <= 5. or f.distance >= 1.8 * f.ego or
        f.ego_drop <= 1. or f.model_request >= -.1 or f.speed - f.ego >= 1.5 or min(f.velocity[:3]) < 0. or
        f.velocity[0] - f.velocity[1] <= .25 or f.velocity[1] - f.velocity[2] <= .35 or
        f.velocity[0] - f.velocity[2] <= 1.3 or f.accel[1] >= -.25):
      self.count = 0
      return False
    if (last is None or f.track != last.track or not 30_000_000 < f.timestamp_ns - last.timestamp_ns < 70_000_000 or
        not 0 < f.radar_ns - last.radar_ns < 100_000_000):
      self.count = 0
    self.last = f
    self.count += 1
    return self.count >= 4


def projection(f: LeadFrame, follow: float, measured: float) -> float:
  """Find a constant request satisfying the MPC spacing objective at 2 s and 4 s."""
  lag = .8  # Combined lag and time constant approximation for this offline fit.
  lead = f.speed
  position = f.distance
  bound = 0.
  for k, horizon in ((1, 2.), (2, 4.)):
    end = f.velocity[k]
    position += lead + end  # Trapezoid over the two-second interval.
    lead = end
    obstacle = position + end ** 2 / (2. * COMFORT_BRAKE)
    duration = horizon - lag
    start = max(0., f.ego + measured * lag)
    initial = .5 * (f.ego + start) * lag
    low, high = -2., 0.
    for _ in range(12):
      request = .5 * (low + high)
      v = max(0., start + GAIN * request * duration)
      travel = min(duration, start / (-GAIN * request))
      ego = initial + .5 * (start + v) * travel
      if ego + STOP_DISTANCE + follow * v + v ** 2 / (2. * COMFORT_BRAKE) > obstacle:
        high = request
      else:
        low = request
    bound = min(bound, high)
  return bound


class HorizonPlanner(CustinBrakeReplayPlanner):
  def __init__(self, CP, CP_SP, **kwargs):
    super().__init__(CP, CP_SP, **kwargs)
    self.arm = HorizonTrial.BASE
    self.evidence = SustainedLead()
    self.supplement = 0.

  def update(self, sm):
    if not isinstance(self.arm, HorizonTrial):
      raise ValueError('Unsupported horizon trial')
    self.trial = BrakeTrial.TAPER if self.arm in (HorizonTrial.TAPER, HorizonTrial.COMBINED) else BrakeTrial.STOCK
    self.use_forecast = self.arm in (HorizonTrial.FUSION, HorizonTrial.BOTH)
    super().update(sm)
    self.supplement = 0.
    if self.arm not in (HorizonTrial.HORIZON, HorizonTrial.BOTH, HorizonTrial.COMBINED):
      self.evidence.update(None)
      return
    f = self.observer.last
    measured = sm['carState'].aEgo
    valid = (isfinite(measured) and self.baseline < 0. and not self.output_should_stop and
             sm['controlsState'].longControlState == LongCtrlState.pid)
    if not self.evidence.update(f if valid else None) or f is None:
      return
    bound = projection(f, self.mpc.params[0, 4], measured)
    target = min(self.output_a_target, max(ACCEL_MIN, bound, self.observer.commands[-1] - 1.5 * self.dt))
    self.supplement = self.output_a_target - target
    self.output_a_target = target
    self.v_desired_filter.x -= self.supplement * self.dt / 2.
