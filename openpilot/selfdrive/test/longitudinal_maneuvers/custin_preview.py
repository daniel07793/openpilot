"""Offline evidence timing only. No access to plans, commands or future samples."""
from collections import deque
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite


@dataclass(frozen=True)
class RadarPoint:
  track: int
  distance: float
  lateral: float  # positive right, matching the model
  relative_speed: float
  path_y: float  # NaN outside the predicted path horizon


@dataclass(frozen=True)
class Observation:
  time: float
  radar_time: float
  valid: bool
  has_lead: bool
  speed: float
  request: float
  four_second_drop: float
  probability: float
  distance: float
  lateral: float
  lead_speed: float
  points: tuple[RadarPoint, ...]


class PreviewHistory:
  """Compare several retrospective definitions of corroboration at the current sample."""
  def __init__(self, *, probability: float | None = 0.15, lateral_limit: float | None = None, path_limit: float = 1.6,
               window: int = 8):
    if window not in (8, 10):
      raise ValueError("Expected an eight or ten sample comparison window")
    self.span = window * 0.05
    self.probability = probability
    self.lateral_limit = lateral_limit
    self.path_limit = path_limit
    self.history: deque[tuple[float, float, dict[int, RadarPoint]]] = deque(maxlen=window)

  def matches(self, obs: Observation, point: RadarPoint) -> bool:
    speed = point.relative_speed + obs.speed
    if not (point.track >= 0 and 15 <= point.distance <= 100 and abs(speed) < 2 and abs(point.lateral - point.path_y) < self.path_limit):
      return False
    if self.probability is None:
      return True
    if not (self.probability <= obs.probability <= 1 and isfinite(obs.distance) and obs.distance > 0 and
            abs(point.distance - obs.distance) < max(4., 0.16 * (obs.distance + 1.52)) and abs(obs.lead_speed - speed) < 2):
      return False
    return self.lateral_limit is None or abs(obs.lateral - point.lateral) < self.lateral_limit

  def update(self, obs: Observation) -> tuple[RadarPoint, ...]:
    if (not obs.valid or obs.has_lead or not 0 <= obs.time - obs.radar_time < 0.08 or
        not all(map(isfinite, (obs.speed, obs.request, obs.four_second_drop))) or obs.speed < 15 / 3.6):
      self.history.clear()
      return ()
    if self.history:
      last, radar_time, _ = self.history[-1]
      if not 0 < obs.time - last < 0.08 or obs.radar_time <= radar_time:
        self.history.clear()
        return ()
    current = {}
    if obs.request < -0.3 and obs.four_second_drop > 2:
      for point in obs.points:
        if self.matches(obs, point):
          if point.track in current:
            self.history.clear()
            return ()
          current[point.track] = point
    self.history.append((obs.time, obs.radar_time, current))
    evidence = []
    for track, point in current.items():
      hits = [(ts, points[track]) for t, ts, points in self.history if obs.time - t < self.span and track in points]
      if len(hits) < 6:
        continue
      # A reused ID or discontinuity cannot count as one continuous target.
      if all(abs(b.distance - a.distance - (tb - ta) * (a.relative_speed + b.relative_speed) / 2) < 2.
             for (ta, a), (tb, b) in pairwise(hits)):
        evidence.append(point)
    return tuple(evidence)


@dataclass(frozen=True)
class Geometry:
  left: float
  right: float
  left_prob: float
  right_prob: float
  primary: int
  secondary: int


class TrackContinuity:
  """Count corroborated frames after an initial detection. Never hand a prediction to another ID."""
  def __init__(self, *, require_both_lines: bool = True, check_vision: bool = False, allow_single_gap: bool = False):
    self.allow_single_gap = allow_single_gap
    self.missed: tuple[float, float] | None = None
    self.check_vision = check_vision
    self.require_both_lines = require_both_lines
    self.last: tuple[float, float, RadarPoint] | None = None

  def update(self, obs: Observation, geometry: Geometry, initial: tuple[RadarPoint, ...]) -> str:
    last, self.last = self.last, None
    missed, self.missed = self.missed, None
    if not obs.valid or not 0 <= obs.time - obs.radar_time < 0.08 or not obs.request < -0.3 or not obs.four_second_drop > 2.:
      return 'none'
    if last is None:
      if len(initial) != 1 or initial[0] not in obs.points:
        return 'none'
      point = initial[0]
    else:
      t, radar_time, old = last
      pts = [p for p in obs.points if p.track == old.track]
      previous_t, previous_radar = missed or (t, radar_time)
      if not 0 < obs.time - previous_t < 0.08 or not 0 < obs.radar_time - previous_radar < 0.1:
        return 'none'
      if self.allow_single_gap and not pts and missed is None:
        # Retain identity for association only. Never emit evidence for the missing frame.
        self.last = last
        self.missed = obs.time, obs.radar_time
        return 'none'
      if len(pts) != 1 or obs.time - t > 0.13 or obs.radar_time - radar_time > 0.15:
        return 'none'
      point = pts[0]
      displacement = (obs.radar_time - radar_time) * (old.relative_speed + point.relative_speed) / 2.
      if abs(point.distance - old.distance - displacement) >= 2. or abs(point.lateral - old.lateral) >= 1.:
        return 'none'
    speed = obs.speed + point.relative_speed
    if not (point.track >= 0 and 0 < point.distance <= 100 and abs(speed) < 2. and isfinite(point.lateral)):
      return 'none'
    self.last = obs.time, obs.radar_time, point
    if point.track in (geometry.primary, geometry.secondary):
      return 'fused'
    if abs(point.lateral - point.path_y) < 1.6:
      return 'path'
    probs = (geometry.left_prob, geometry.right_prob)
    lane = (all(0 <= p <= 1 for p in probs) and (min(probs) if self.require_both_lines else max(probs)) > 0.5 and
            2.5 < geometry.right - geometry.left < 4.5 and geometry.left < point.lateral < geometry.right)
    if (lane and 0.15 <= obs.probability <= 1 and isfinite(obs.distance) and obs.distance > 0 and
        abs(obs.distance - point.distance) < max(4., 0.16 * (obs.distance + 1.52)) and abs(obs.lead_speed - speed) < 2.):
      return 'lane'
    if (self.check_vision and 0.5 < obs.probability <= 1 and isfinite(obs.distance) and obs.distance > 0 and
        abs(obs.distance - point.distance) < max(4., 0.16 * (obs.distance + 1.52)) and abs(obs.lead_speed - speed) < 2. and
        abs(obs.lateral - point.lateral) < 1.8 and 2.5 < geometry.right - geometry.left < 4.5 and
        geometry.left < point.lateral < geometry.right):
      return 'vision'
    # Continue checking the raw track for association, but count no evidence for this sample.
    return 'none'
