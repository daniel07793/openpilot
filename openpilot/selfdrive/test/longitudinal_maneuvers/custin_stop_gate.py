"""Offline acceptance gate for the three fixed-obstacle scenarios. Exit 1 on any failure."""
import argparse
import csv
from itertools import product
from math import exp, isfinite
from pathlib import Path

import numpy as np

# The complete original grid, including the weakest responses.
PLANTS = tuple(product((7, 11, 16, 20), (0.45, 0.7, 0.95, 1.15), (0.15, 0.3, 0.45), (0.05, 0.2)))
# Recording seconds, km/h and meters. Earlier evidence runs must not replace the original fixtures.
STARTS = {
  'S1': (128.415294789, 17.841757393, 21.600000381),
  'S2': (192.209651533, 19.535442352, 21.950000763),
  'S3': (450.443456853, 24.201198578, 20.299999237),
}
CASES = tuple(STARTS)
STEP = 0.05
# Requested final separation for the fixed-obstacle experiment, in simulated meters.
MIN_GAP, TARGET_GAP, MAX_GAP = 2.00, 2.25, 3.00
# Provisional tolerance for slightly longer stops, scored separately from the preferred band.
TOLERATED_GAP = 3.20


def stop_outcome(status: str, gap: float, end_speed: float) -> str:
  """Classify the first stop. For this stationary target with no reverse motion the final gap is the minimum."""
  if not isfinite(gap) or not isfinite(end_speed) or end_speed < 0 or status not in ('collision', 'unfinished', 'stopped'):
    return 'invalid'
  if gap <= 0 or status == 'collision':
    return 'collision'
  if status != 'stopped' or end_speed != 0:
    return 'unfinished'
  if gap < MIN_GAP:
    return 'too_close'
  if gap <= MAX_GAP:
    return 'in_range'
  return 'slightly_far' if gap <= TOLERATED_GAP else 'too_far'


def optimistic_distance(speed: float, accel: float, history: list[float], plant: tuple[int, float, float, float]) -> float:
  """Distance to rest under the most negative allowed request ramp in the simplified plant."""
  lag, gain, tau, bias = plant
  if len(history) < lag or speed < 0 or not all(map(isfinite, (speed, accel, *history))):
    raise ValueError("Invalid starting state")
  commands = history[-lag:]
  travel = 0.
  for _ in range(400):
    if speed == 0.:
      return travel
    # Use the largest permitted rate even at speeds where the simulator is more restrictive.
    commands.append(max(-3.5, commands[-1] - 3.5 * STEP))
    accel_next = accel + (1 - exp(-STEP / tau)) * (gain * commands[-lag] + bias - accel)
    speed_next = speed + STEP * (accel + accel_next) / 2
    if speed_next <= 0:
      return travel + STEP * speed ** 2 / (2 * (speed - speed_next))
    travel += STEP * (speed + speed_next) / 2
    speed, accel = speed_next, accel_next
  return float('inf')


def assess_trace(gap: np.ndarray, speed: np.ndarray) -> str:
  if (gap.ndim != 1 or gap.size == 0 or gap.shape != speed.shape or not np.isfinite(gap).all() or
      not np.isfinite(speed).all() or (speed < 0).any()):
    return 'invalid'
  if np.min(gap) <= 0:
    return 'collision'
  return 'stopped' if speed[-1] == 0 else 'unfinished'


def failures(rows) -> list[str]:
  missing = set(product(CASES, PLANTS))
  problems = []
  for row in rows:
    key = (row['case'], (int(row['lag']), float(row['gain']), float(row['tau']), float(row['bias'])))
    if key not in missing:
      problems.append(f"unexpected or duplicate {key}")
      continue
    missing.remove(key)
    try:
      start = tuple(float(row[field]) for field in ('start', 'kph', 'gap'))
    except (KeyError, TypeError, ValueError):
      problems.append(f"missing or invalid initial conditions for {key}")
      continue
    if not np.allclose(start, STARTS[key[0]], rtol=0., atol=1e-6):
      problems.append(f"wrong initial conditions for {key}")
      continue
    gap = float(row['min_gap'])
    outcome = stop_outcome(row['status'], gap, float(row['end_speed']))
    if outcome not in ('in_range', 'slightly_far'):
      problems.append(f"{key} {outcome} min_gap={gap:.4f} end_speed={row['end_speed']}")
  if missing:
    problems.append(f"missing {len(missing)} cases")
  return problems


if __name__ == '__main__':
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('results', type=Path, help="One summary row per case and plant")
  args = parser.parse_args()
  with args.results.open() as f:
    issues = failures(csv.DictReader(f))
  for issue in issues:
    print(issue)
  print('FAIL' if issues else 'PASS')
  raise SystemExit(int(bool(issues)))
