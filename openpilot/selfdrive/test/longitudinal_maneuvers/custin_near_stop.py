"""Offline-only release experiment for Custin. Requires the P6 replay planner."""
from math import isfinite

from openpilot.selfdrive.controls.lib.custin_lead import read_frame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import COMFORT_BRAKE, STOP_DISTANCE
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_release import ReleasePlanner, ReleaseTrial


class NearStop:
  """Hold evidence, never a command. Require a new matched lead on every call."""
  def __init__(self):
    self.reset()

  def reset(self):
    self.last = None
    self.out_ns = 0
    self.seq = 0
    self.until = 0

  def limit(self, sm, now, target, previous, stop, weak_frames, ratio, dt):
    f = read_frame(sm, now)
    out = sm.logMonoTime.get('carOutput', 0)
    if (f is None or not f.matches() or not sm.valid.get('carOutput', False) or not 0 < out <= now or now - out >= 100_000_000 or
        not isfinite(sm['carState'].aEgo) or sm['controlsState'].longControlState != LongCtrlState.pid or stop or
        not isfinite(previous) or previous >= -.35 or not isfinite(target) or target >= 0.):
      self.reset()
      return target
    command = sm['carOutput'].actuatorsOutput.accel
    if not -3.51 <= command < -.35:
      self.reset()
      return target

    last = self.last
    continuous = (last is not None and last.track == f.track and out > self.out_ns and
                  30_000_000 < f.timestamp_ns - last.timestamp_ns < 70_000_000 and 0 < f.radar_ns - last.radar_ns < 100_000_000)
    if not continuous:
      self.reset()
    self.last, self.out_ns = f, out
    self.seq += 1
    if continuous and weak_frames >= 6 and ratio is not None and isfinite(ratio) and ratio < .80:
      self.until = now + 2_000_000_000

    if (self.seq < 4 or now > self.until or not -.5 <= f.speed <= 4. or f.ego <= 1. or f.ego - f.speed <= .5 or
        max(f.velocity[1:3]) >= 2. or f.acceleration >= .3):
      return target
    # MPC braking-distance terms only. STOP_DISTANCE is a trigger, not the simulated stopping gap.
    offset = f.distance + (max(0., f.speed)**2 - f.ego**2) / (2. * COMFORT_BRAKE)
    if offset >= STOP_DISTANCE:
      return target
    return min(target, max(command, previous) + .35 * dt)


class NearStopReplayPlanner(ReleasePlanner):
  def __init__(self, *args, **kwargs):
    super().__init__(*args, **kwargs)
    self.near = NearStop()
    self.edit = 0.

  def update(self, sm):
    super().update(sm)
    self.edit = 0.
    if self.arm != ReleaseTrial.LIMIT_ONE_RELEASE:
      self.near.reset()
      return
    target = self.near.limit(sm, sm.logMonoTime['longitudinalPlan'], self.output_a_target, self.start_accel, self.output_should_stop,
                             self.observer.weak_frames, self.margin.body.ratio, self.dt)
    self.edit = self.output_a_target - target
    self.v_desired_filter.x -= self.edit * self.dt / 2.
    self.output_a_target = target
