"""Read-only comparison against the published Custin acceleration target. No controller or publisher access."""
from collections import deque
from dataclasses import dataclass
from math import exp, isfinite

from opendbc.car.hyundai.values import CAR
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.lib.custin_lead import LeadFrame, read_frame
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState

# Descriptive fit to 12,261 negative Custin requests, sampled at model rate.
GAIN = 0.87914425038
BIAS = 0.009806863
LAG_FRAMES = round(0.40 / DT_MDL)
DECAY = exp(-DT_MDL / 0.40)
WINDOW = round(0.50 / DT_MDL)
DEADBAND = 0.20
CONFIRM = 4


@dataclass(frozen=True)
class BrakeComparison:
  model_ns: int
  track: int
  gap_m: float
  ego_mps: float
  lead_mps: float
  lead_drop_4s: float
  lead_drop_6s: float
  controller_accel: float
  measured_accel: float
  expected_accel: float | None
  shortfall: float | None
  plan_accel: float
  preview_accel: float
  response_extra: float


def supports_observer(cp) -> bool:
  return cp.carFingerprint == CAR.HYUNDAI_CUSTIN_1ST_GEN and cp.openpilotLongitudinalControl and not cp.radarUnavailable


class CustinBrakeObserver:
  def __init__(self):
    self.commands: deque[float] = deque(maxlen=LAG_FRAMES)
    self.errors: deque[tuple[float, float]] = deque(maxlen=WINDOW)
    self.reset()

  def reset(self):
    self.last: LeadFrame | None = None
    self.output_ns = 0
    self.commands.clear()
    self.errors.clear()
    self.expected = 0.
    self.warmup = 0
    self.weak_frames = 0
    self.closing_frames = 0
    self.active = False
    self.previous = 0.
    self.extra = 0.

  def _response(self, command: float, measured: float) -> float | None:
    # Compare current acceleration with a delayed, filtered command, never the new plan.
    if len(self.commands) < LAG_FRAMES:
      self.expected = measured
    else:
      self.expected = DECAY * self.expected + (1. - DECAY) * (GAIN * self.commands[0] + BIAS)
      self.errors.append((measured - self.expected, self.expected))
      self.warmup += 1
    self.commands.append(command)
    if self.warmup < 24 or any(expected >= -0.35 for _, expected in self.errors):
      return None
    return sum(error for error, _ in self.errors) / WINDOW

  def update(self, sm, now_ns: int, plan: float, should_stop: bool) -> BrakeComparison | None:
    f = read_frame(sm, now_ns)
    output_ns = sm.logMonoTime.get('carOutput', 0)
    if (f is None or not f.matches() or should_stop or sm['controlsState'].longControlState != LongCtrlState.pid or
        not sm.valid.get('carOutput', False) or not 0 < output_ns <= now_ns or now_ns - output_ns >= 100_000_000):
      self.reset()
      return None

    command = sm['carOutput'].actuatorsOutput.accel
    measured = sm['carState'].aEgo
    if (not all(map(isfinite, (command, measured, plan))) or not -3.51 <= command <= 2.01 or
        f.ego <= 5. or f.speed <= 2.):
      self.reset()
      return None
    last = self.last
    if last and (f.track != last.track or not 30_000_000 < f.timestamp_ns - last.timestamp_ns < 70_000_000 or
                 f.radar_ns <= last.radar_ns or output_ns <= self.output_ns):
      self.reset()
      return None
    self.last, self.output_ns = f, output_ns
    shortfall = self._response(command, measured)
    self.weak_frames = self.weak_frames + 1 if shortfall is not None and shortfall > DEADBAND else 0

    v0, v2, v4, v6 = f.velocity[:4]
    closing = f.ego - f.speed
    slowing = (f.distance < 1.8 * f.ego and f.ego_drop > 1. and f.model_request < -0.1 and
               v0 > v2 and v0 - v4 > 1. and f.accel[1] < -0.25 and closing > -1.5 and plan < 0.)
    disagreement = f.acceleration > 0.1 and f.acceleration - f.accel[0] > 0.3 and v2 < f.speed
    enter = (slowing and v0 - v2 > 0.25 and v0 - v4 > 1.3 and f.distance < 1.65 * f.ego and
             ((closing > 0.5 and f.model_request < -0.3) or disagreement))
    self.closing_frames = self.closing_frames + 1 if enter else 0
    self.active = slowing and (self.active or self.closing_frames >= CONFIRM)
    if not self.active or last is None:
      self.extra = 0.
      self.previous = plan
      return None

    dt = (f.timestamp_ns - last.timestamp_ns) * 1e-9
    # P1 preview on the unmodified plan. Six-second velocity is diagnostic only.
    demand = (v0 - v4) / 4. + closing / 2.5 + (1.5 * f.ego - f.distance) / 6.
    self.previous = min(plan, max(-1.6, -demand, self.previous - 1.5 * dt), max(-1.6, self.previous + 0.1 * dt))
    if self.weak_frames >= CONFIRM and shortfall is not None and -2. < self.previous < -0.35:
      self.extra = min(0.4, (shortfall - DEADBAND) / GAIN, self.extra + 0.04, -self.previous * 0.30)
    else:
      self.extra = 0.
    preview = self.previous - self.extra
    if preview >= plan - 1e-6:
      return None
    return BrakeComparison(f.timestamp_ns, f.track, f.distance, f.ego, f.speed, v0 - v4, v0 - v6, command, measured,
                           self.expected if self.warmup else None, shortfall, plan, preview, self.extra)
