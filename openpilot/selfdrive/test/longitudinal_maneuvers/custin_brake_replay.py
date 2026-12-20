"""Offline Custin longitudinal experiments. Never import this module from a driving process."""
from enum import Enum
from math import isfinite

from opendbc.car.interfaces import ACCEL_MIN
from openpilot.selfdrive.controls.lib.custin_brake_observer import CustinBrakeObserver
from openpilot.selfdrive.controls.lib.custin_lead import read_frame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_replay import CustinReplayPlanner
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_response import BrakeMargin


class BrakeTrial(Enum):
  STOCK = 'stock'
  EARLY = 'early'
  BOTH = 'both'
  SUSTAINED = 'sustained'
  HOLD = 'hold'
  RESERVE = 'reserve'
  RECHECK = 'recheck'
  MARGIN = 'margin'
  TAPER = 'taper'
  EARLIER = 'earlier'


class CustinBrakeReplayPlanner(CustinReplayPlanner):
  """Use the last applied command, never the current plan, as simulated feedback."""
  def __init__(self, CP, CP_SP, **kwargs):
    super().__init__(CP, CP_SP, **kwargs)
    self.trial = BrakeTrial.STOCK
    self.observer = CustinBrakeObserver()
    self.sustained_frames = 0
    self.confirmed = False
    self.response_extra = 0.
    self.baseline = 0.
    self.remaining = 0.
    self.reserve_track = -1
    self.margin = BrakeMargin()

  def update(self, sm):
    super().update(sm)
    self.baseline = float(self.output_a_target)
    self.response_extra = 0.
    now = sm.logMonoTime.get('longitudinalPlan', 0)
    last = self.observer.last
    last_output = self.observer.output_ns
    result = self.observer.update(sm, now, self.baseline, self.output_should_stop)
    f = self.observer.last
    # A brief slowdown that levels off by 2 s should not start an extra brake request.
    if f is None or not self.observer.active:
      self.confirmed = False
    sustained = f is not None and self.observer.closing_frames > 0 and f.velocity[1] - f.velocity[2] > 0.35
    self.sustained_frames = self.sustained_frames + 1 if sustained else 0
    self.confirmed |= self.sustained_frames >= 4
    if not isinstance(self.trial, BrakeTrial):
      raise ValueError("Unsupported brake trial")
    gated = self.trial not in (BrakeTrial.STOCK, BrakeTrial.EARLY, BrakeTrial.BOTH)
    if self.trial == BrakeTrial.STOCK or (gated and not self.confirmed):
      # A disabled preview must not accumulate a large first step if later enabled.
      self.observer.previous = self.baseline
      self.observer.extra = 0.
    target = self.baseline
    if result is not None and self.trial != BrakeTrial.STOCK:
      target = self.observer.previous
      if self.trial != BrakeTrial.EARLY:
        target -= self.observer.extra
    duplicate = False
    lead_target = target
    if self.trial == BrakeTrial.HOLD:
      target = self._hold(target)
    elif self.trial in (BrakeTrial.RESERVE, BrakeTrial.RECHECK, BrakeTrial.MARGIN, BrakeTrial.TAPER, BrakeTrial.EARLIER):
      if self.trial != BrakeTrial.RESERVE and f is None and last is not None:
        frame = read_frame(sm, now)
        output = sm.logMonoTime.get('carOutput', 0)
        # Never brake on repeated radar data. Retain only a time-limited body-response flag.
        duplicate = (frame is not None and frame.matches() and frame.track == last.track and frame.radar_ns == last.radar_ns and
                     30_000_000 < frame.timestamp_ns - last.timestamp_ns < 70_000_000 and not self.output_should_stop and
                     frame.ego > 5. and frame.speed > 2. and isfinite(sm['carState'].aEgo) and self.baseline < 0. and
                     sm['controlsState'].longControlState == LongCtrlState.pid and sm.valid.get('carOutput', False) and
                     output > last_output and 0 <= now - output < 100_000_000 and -3.51 <= sm['carOutput'].actuatorsOutput.accel <= 2.01)
        self.remaining = max(0., self.remaining - self.dt) if duplicate else 0.
      else:
        target = self._reserve(target)
    else:
      self.remaining = 0.
    if self.trial in (BrakeTrial.MARGIN, BrakeTrial.TAPER, BrakeTrial.EARLIER):
      self.margin.body.update(sm, now, self.output_should_stop)
      target = self.margin.update(f, now, self.confirmed and self.observer.weak_frames >= self.weak_threshold, duplicate, target)
      if self.trial == BrakeTrial.TAPER and self.margin.body.ratio is not None:
        ratio = self.margin.body.ratio
        keep = min(1., max(.75, 1. - 10. * (ratio - .70)))
        forecast = min(1., max(0., (.92 - ratio) / .16))
        target = self.baseline - forecast * (self.baseline - lead_target) - keep * (lead_target - target)
    target = min(self.baseline, max(ACCEL_MIN, target))
    self.response_extra = max(0., min(self.baseline, self.observer.previous) - target)
    # Replace just the current half of the planner's trapezoidal integration.
    self.v_desired_filter.x += (target - self.baseline) * self.dt / 2.
    self.output_a_target = target

  def _hold(self, target: float) -> float:
    f = self.observer.last
    if (f is None or self.baseline >= 0. or f.ego_drop <= 1. or f.model_request >= -0.1 or
        f.velocity[0] - f.velocity[2] <= 1. or f.distance >= 1.8 * f.ego or f.speed - f.ego >= 1.5):
      self.remaining = 0.
      return target
    if self.confirmed and self.observer.weak_frames >= 8:
      self.remaining = 1.5
    if self.remaining <= 0.:
      return target
    self.remaining = max(0., self.remaining - self.dt)
    last_command = self.observer.commands[-1]
    return min(target, max(-2.2, last_command - self.dt))

  @property
  def weak_threshold(self) -> int:
    return 4 if self.trial == BrakeTrial.EARLIER else 6

  def _reserve(self, target: float) -> float:
    f = self.observer.last
    # Do not carry a weak-response observation past lost tracking or a withdrawn slowdown.
    if (f is None or self.baseline >= 0. or f.ego_drop <= 1. or f.model_request >= -0.1 or
        f.velocity[0] - f.velocity[2] <= 1. or f.velocity[1] - f.velocity[2] <= 0.35):
      self.remaining = 0.
      return target
    if self.confirmed and self.observer.weak_frames >= self.weak_threshold:
      self.remaining = 2.
      self.reserve_track = f.track
    if f.track != self.reserve_track:
      self.remaining = 0.
    if self.remaining <= 0.:
      return target
    self.remaining = max(0., self.remaining - self.dt)
    if self.trial != BrakeTrial.RESERVE and not self.confirmed:
      return target
    # Include the predicted change in lead speed even while current radar range is increasing.
    closing = f.ego - f.velocity[2]
    command = self.observer.commands[-1]
    return min(target, max(-2.4, -max(0., closing), command - 1.5 * self.dt))
