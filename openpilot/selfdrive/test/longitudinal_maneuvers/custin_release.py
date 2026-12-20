"""Offline Custin replay: separate the MPC initial speed from brake release."""
from enum import Enum
from math import isfinite

from openpilot.selfdrive.controls.lib.custin_lead import read_frame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_brake_replay import BrakeTrial, CustinBrakeReplayPlanner
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_horizon import SustainedLead


class ReleaseTrial(Enum):
  STOCK = 'base'
  MEASURED = 'measured'
  MEASURED_RELEASE = 'measured_release'
  SPEED = 'speed'
  RELEASE = 'release'
  BOTH = 'both'
  TAPER = 'taper'
  TAPER_MEASURED = 'taper_measured'
  TAPER_MEASURED_RELEASE = 'taper_measured_release'
  TAPER_SPEED = 'taper_speed'
  TAPER_RELEASE = 'taper_release'
  TAPER_BOTH = 'taper_both'
  LIMIT_HALF = 'taper_limit_half'
  LIMIT_ONE = 'taper_limit_one'
  LIMIT_HALF_RELEASE = 'taper_limit_half_release'
  LIMIT_ONE_RELEASE = 'taper_limit_one_release'

  @property
  def limit(self) -> float | None:
    if self in (self.LIMIT_HALF, self.LIMIT_HALF_RELEASE):
      return .5
    if self in (self.LIMIT_ONE, self.LIMIT_ONE_RELEASE):
      return 1.
    return None

  @property
  def measured(self) -> bool:
    return self in (self.MEASURED, self.MEASURED_RELEASE, self.TAPER_MEASURED, self.TAPER_MEASURED_RELEASE)

  @property
  def release(self) -> bool:
    return self in (self.RELEASE, self.BOTH, self.MEASURED_RELEASE, self.TAPER_RELEASE, self.TAPER_BOTH, self.TAPER_MEASURED_RELEASE,
                    self.LIMIT_HALF_RELEASE, self.LIMIT_ONE_RELEASE)

  @property
  def taper(self) -> bool:
    return self.limit is not None or self in (self.TAPER, self.TAPER_MEASURED, self.TAPER_MEASURED_RELEASE, self.TAPER_SPEED,
                                              self.TAPER_RELEASE, self.TAPER_BOTH)


class ReleasePlanner(CustinBrakeReplayPlanner):
  def __init__(self, CP, CP_SP, **kwargs):
    super().__init__(CP, CP_SP, **kwargs)
    self.arm = ReleaseTrial.STOCK
    self.evidence = SustainedLead()
    self.ready = False
    self.release_extra = 0.
    self.start_accel = 0.

  def _update_mpc(self, sm, personality):
    # Keep the planner filter and cruise law intact. Vary only the initial speed supplied to the MPC.
    now = sm.logMonoTime.get('longitudinalPlan', 0)
    frame = read_frame(sm, now)
    car = sm['carState']
    nominal = self.v_desired_filter.x
    self.start_accel = self.output_a_target
    valid = (sm['controlsState'].longControlState == LongCtrlState.pid and self.start_accel < 0. and
             not self.output_should_stop and isfinite(car.aEgo))
    self.ready = self.evidence.update(frame if valid else None)
    correction = 0.
    if self.arm.measured and isfinite(car.vEgo):
      correction = car.vEgo - nominal
    elif self.arm.limit is not None:
      # Only correct excess speed error with an ongoing brake request and a fresh matched lead.
      if (valid and self.start_accel < -.35 and frame is not None and frame.matches() and car.vEgo > 2. and
          abs(car.vEgoRaw - car.vEgo) < .2):
        correction = max(0., car.vEgo - nominal - self.arm.limit)
    elif self.ready and self.arm in (ReleaseTrial.SPEED, ReleaseTrial.BOTH, ReleaseTrial.TAPER_SPEED, ReleaseTrial.TAPER_BOTH):
      if abs(car.vEgoRaw - car.vEgo) < .2:
        correction = min(.5, max(0., car.vEgo - nominal))
    try:
      self.v_desired_filter.x = nominal + correction
      super()._update_mpc(sm, personality)
    finally:
      self.v_desired_filter.x = nominal
    self.filtered = nominal
    self.correction = correction

  def update(self, sm):
    if not isinstance(self.arm, ReleaseTrial):
      raise ValueError("Unknown release trial")
    self.trial = BrakeTrial.TAPER if self.arm.taper else BrakeTrial.STOCK
    super().update(sm)
    self.release_extra = 0.
    if (not self.arm.release or
        not self.ready or self.observer.last is None or self.output_should_stop or self.output_a_target >= 0.):
      return
    # Only slow the withdrawal of an existing brake request. Never deepen the previous request.
    last_command = self.observer.commands[-1]
    bound = max(self.start_accel, last_command) + .35 * self.dt
    target = min(self.output_a_target, bound)
    self.release_extra = self.output_a_target - target
    self.v_desired_filter.x -= self.release_extra * self.dt / 2.
    self.output_a_target = target
