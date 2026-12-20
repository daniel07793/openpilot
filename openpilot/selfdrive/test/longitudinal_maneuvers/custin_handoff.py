"""P14 offline replay only. Never changes shouldStop, PID state, or Hyundai actuator logic."""
from math import isfinite

from openpilot.selfdrive.controls.lib.custin_lead import read_frame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.test.longitudinal_maneuvers.custin_near_stop import NearStop, NearStopReplayPlanner, ReleaseTrial


def taper(base: float, limited: float, speed: float, distance: float, measured: float, dt: float) -> float:
  """Only unwind P13's extra request, using current deceleration as a rough spacing proxy."""
  if limited >= base or measured >= -.1:
    return limited
  room = distance - speed**2 / (-2. * measured)
  weight = min(1., max(0., room - 2.5))
  x = min(1., max(0., (3.5 - speed) / 2.5))
  return limited + weight * min((base - limited) * x*x*(3. - 2.*x), (1.8 - .35)*dt)


class TaperedNearStop(NearStop):
  def limit(self, sm, now, target, previous, stop, weak_frames, ratio, dt):
    value = super().limit(sm, now, target, previous, stop, weak_frames, ratio, dt)
    if self.last is None or value >= target:
      return value
    return taper(target, value, self.last.ego, self.last.distance, sm['carState'].aEgo, dt)


class ReturnToPID:
  def __init__(self):
    self.reset()

  def reset(self):
    self.last = None
    self.output = self.armed_until = self.until = 0
    self.stopping = False

  def apply(self, sm, now, target, stop, edited, dt):
    f = read_frame(sm, now)
    out = sm.logMonoTime.get('carOutput', 0)
    state = sm['controlsState'].longControlState
    if (f is None or not f.matches() or not sm.valid.get('carOutput', False) or not 0 < out <= now or now - out >= 100_000_000 or
        not isfinite(sm['carState'].aEgo) or not isfinite(target) or target >= 0. or state not in (LongCtrlState.pid, LongCtrlState.stopping)):
      self.reset()
      return target
    cmd = sm['carOutput'].actuatorsOutput.accel
    if (not -3.51 <= cmd < -.35 or f.ego <= 1. or not -.5 <= f.speed <= 2. or f.ego - f.speed <= .5 or
        max(f.velocity[1:3]) >= 2. or f.acceleration >= .3):
      self.reset()
      return target
    if self.last and (self.last.track != f.track or not 30_000_000 < f.timestamp_ns-self.last.timestamp_ns < 70_000_000 or
                      not 0 < f.radar_ns-self.last.radar_ns < 100_000_000 or out <= self.output):
      self.reset()
      return target
    self.last, self.output = f, out
    if edited:
      self.armed_until = now + 1_000_000_000
    if now > self.armed_until:
      self.until = 0
      self.stopping = False
      return target
    if self.stopping and not stop and state == LongCtrlState.stopping:
      self.until = now + 250_000_000
    self.stopping = stop
    if stop or now >= self.until:
      return target
    return min(target, cmd + 1.2 * dt)


class HandoffReplayPlanner(NearStopReplayPlanner):
  def __init__(self, *args, fade=True, bridge=True, **kwargs):
    super().__init__(*args, **kwargs)
    if fade:
      self.near = TaperedNearStop()
    self.bridge = ReturnToPID() if bridge else None

  def update(self, sm):
    super().update(sm)
    if self.bridge is None:
      return
    if self.arm != ReleaseTrial.LIMIT_ONE_RELEASE:
      self.bridge.reset()
      return
    target = self.bridge.apply(sm, sm.logMonoTime['longitudinalPlan'], self.output_a_target, self.output_should_stop,
                               self.edit > 0., self.dt)
    adjust = self.output_a_target - target
    self.edit += adjust
    self.v_desired_filter.x -= adjust * self.dt / 2.
    self.output_a_target = target
