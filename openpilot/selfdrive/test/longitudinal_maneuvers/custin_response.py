"""Causal response estimate and additional slowing for the offline Custin planner only."""
from collections import deque
from math import isfinite

from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.lib.custin_brake_observer import BIAS, DECAY, LAG_FRAMES
from openpilot.selfdrive.controls.lib.custin_lead import LeadFrame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState


class BodyResponse:
  def __init__(self):
    self.commands: deque[float] = deque(maxlen=LAG_FRAMES)
    self.samples: deque[tuple[float, float]] = deque(maxlen=round(1.5 / DT_MDL))
    self.reset()

  def reset(self):
    self.commands.clear()
    self.samples.clear()
    self.filtered = 0.
    self.previous_ns = self.previous_output = self.previous_state = 0
    self.ratio: float | None = None

  def update(self, sm, now: int, stop: bool):
    required = ['carState', 'carControl', 'controlsState']
    times = sm.logMonoTime
    if (stop or not sm.all_checks(service_list=required) or not sm.valid.get('carOutput', False) or
        any(not 0 <= now - times.get(k, 0) < 100_000_000 for k in [*required, 'carOutput']) or
        times['carOutput'] <= self.previous_output or times['carState'] <= self.previous_state):
      self.reset()
      return
    car, control = sm['carState'], sm['carControl']
    cmd = sm['carOutput'].actuatorsOutput.accel
    if (car.brakePressed or car.gasPressed or car.standstill or not control.longActive or control.cruiseControl.override or
        sm['controlsState'].forceDecel or sm['controlsState'].longControlState != LongCtrlState.pid or
        not isfinite(car.aEgo) or not -3.51 <= cmd <= 2.01):
      self.reset()
      return
    if not 25_000_000 < now - self.previous_ns < 75_000_000:
      self.reset()
    self.previous_ns, self.previous_output, self.previous_state = now, times['carOutput'], times['carState']
    if len(self.commands) == LAG_FRAMES:
      self.filtered = DECAY * self.filtered + (1. - DECAY) * self.commands[0]
      self.samples.append((self.filtered, car.aEgo - BIAS))
    else:
      self.filtered = cmd
    self.commands.append(cmd)
    # A rolling least-squares slope. Do not interpret the result as mechanical brake efficiency.
    self.ratio = None
    if len(self.samples) == self.samples.maxlen and max(u for u, _ in self.samples) < -0.2:
      energy = sum(u*u for u, _ in self.samples)
      if energy > len(self.samples) * .9**2:
        self.ratio = sum(u*a for u, a in self.samples) / energy


class BrakeMargin:
  def __init__(self):
    self.body = BodyResponse()
    self.reset()

  def reset(self):
    self.track = -1
    self.until = 0
    self.count = 0
    self.strength = 0.

  def update(self, f: LeadFrame | None, now: int, weak: bool, duplicate: bool, target: float) -> float:
    if duplicate:
      self.count = 0
      return target
    if f is None or not self.body.commands or target >= 0.:
      self.reset()
      return target
    if self.track != f.track:
      self.reset()
      self.track = f.track
    if weak:
      self.until = now + 3_000_000_000
    sustained = (f.ego_drop > 1. and f.model_request < -.1 and f.velocity[0] - f.velocity[2] > 1. and
                 f.velocity[1] - f.velocity[2] > .35 and f.ego > f.velocity[2])
    self.count = self.count + 1 if sustained else 0
    if not sustained or now > self.until:
      self.strength = 0.
      return target
    if self.body.ratio is not None:
      self.strength = min(1., max(0., (.70 - self.body.ratio) / .04))
    if self.count < 4 or not self.strength:
      return target
    need = min(1.5, .45 * (f.ego - f.velocity[2]))
    proposed = target - self.strength * max(0., need + target)
    return min(target, max(proposed, self.body.commands[-1] - 1.5 * DT_MDL))
