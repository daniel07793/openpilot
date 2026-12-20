"""Low-speed reference for a fixed-obstacle simulation. No vehicle interface."""
from dataclasses import dataclass
from math import isfinite

import numpy as np


@dataclass(frozen=True)
class StopProfile:
  # Median magnitudes for 1 through 5 km/h, in m/s².
  deceleration: tuple[float, ...]
  scale_by_distance: bool = True

  def __post_init__(self):
    if len(self.deceleration) != 5 or not all(isfinite(a) and a > 0 for a in self.deceleration):
      raise ValueError("Expected five finite positive deceleration magnitudes")

  @classmethod
  def from_stops(cls, samples: np.ndarray):
    if samples.ndim != 2 or samples.shape[1] != 5 or samples.shape[0] < 2:
      raise ValueError("Expected multiple complete stops")
    if not np.isfinite(samples).all() or np.any(samples >= 0):
      raise ValueError("Expected braking accelerations")
    return cls(tuple(np.median(-samples, axis=0)))

  def reference(self, speed: float) -> float:
    """Magnitude at projected speed in m/s, with a linear tail to rest."""
    return float(np.interp(speed * 3.6, range(6), (0., *self.deceleration)))

  def blend(self, base: float, speed: float, remaining: float) -> float:
    """Compare a fitted deceleration curve at the end of the modeled lag."""
    if not all(map(isfinite, (base, speed, remaining))) or base <= 0 or not 0 < speed < 5 / 3.6 or remaining <= 0:
      return base
    required = speed ** 2 / (2 * remaining)
    if required >= base:
      return base
    # Enter and leave the measured speed range gradually.
    weight = min(1., 5. - speed * 3.6, speed * 3.6)
    target = self.reference(speed)
    if self.scale_by_distance and target > base:
      # Reduce early stopping when available distance exceeds the human reference.
      weight *= min(1., required / target)
    return max(required, base + weight * (target - base))
