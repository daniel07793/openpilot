"""Keeps the car from sitting on the inner side of its lane in bends.

The driving model asks for a line 0.2-0.5 m towards the inside of a bend. This adds a small outward steering request that stays
steady through the whole bend: it comes in and goes out with the bend itself and is only adjusted slowly, so that it does not
pull in turns with the model. It only ever steers to the outside of the bend ahead, and it fades out once the
car is past the middle. It also ends in time before the car passes a vehicle in the lane on that side.
"""
import numpy as np

from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA

MIN_SPEED = 30 / 3.6  # m/s
MIN_LINE_PROB = 0.7
LANE_WIDTH = (2.6, 4.2)  # m
LINES_LOST_TIME = 1.0  # s, keeps steady through a short gap in the lines
# Where a lane widens into two, a car a little to one side can make the model choose another lane: be back on its line before that
WIDENING = 0.2  # m
WIDENING_TIME = 2.0  # s ahead
WIDENING_TAU = 0.25  # s
WIDENING_HOLD = 5.0  # s
BEND_WINDOW = (1.0, 4.0)  # s ahead, the mean bend in there sets the request, so that it comes and goes smoothly and in time
BEND_TAU = 2.0  # s
# 1/m, by side of the bend: no correction below the first value, full from the second on. The car keeps to the middle by itself in
# gentle bends to the right, but not in those to the left
CURVATURE_BP = {-1: (1 / 5000, 1 / 1000), 1: (1 / 1000, 1 / 400)}

START = 0.10  # m/s^2, lateral, for the first bend
MAX_ACCEL = 0.15  # m/s^2, lateral
OFFSET_TAU = 2.0  # s
COMFORT = (0.0, 0.15)  # m inside the middle, where the request is left as it is
ADJUST = 0.03  # m/s^2 per m and s outside of that
PAST = 0.30  # m past the middle, where nothing is left of the request
RATE = 0.03  # m/s^3, comes and goes over a few seconds
RATE_RELEASE = 0.50  # m/s^3, when it has to go

# A vehicle in the next lane that we are about to pass. The blind spot light comes on early for those from behind, but for these only
# once they are beside us, and the car needs a few seconds to get back to the model's line
TRAFFIC_NEAR = 8.0  # m ahead
TRAFFIC_TIME = 4.0  # s until we are at its rear
TRAFFIC_RANGE = 60.0  # m
TRAFFIC_LANE = (2.0, 5.0)  # m to the side of the middle of our lane
TRAFFIC_SPEED = 2.0  # m/s over ground, our way: guard rails, signs and oncoming traffic do not count
TRAFFIC_SEEN = 0.2  # s
TRAFFIC_HOLD = 2.0  # s
RATE_TRAFFIC = 0.10  # m/s^3


class LaneCentering:
  def __init__(self) -> None:
    self.reset()

  def reset(self) -> None:
    self.accel = 0.0  # m/s^2, positive to the right
    self.level = {-1: START, 1: START}  # m/s^2, what bends to the left and to the right have needed so far
    self.bend = 0.0  # 1/m
    self.offset: float | None = None  # m, to the right of the middle of the lane
    self.position = 0.0  # m, the same, not smoothed
    self.lost = 0  # frames without clear lines
    self.widening = 0.0  # m, how much wider the lane gets ahead
    self.hold = 0  # frames without correction left, after a widening lane
    self.traffic_seen = {-1: 0, 1: 0}  # frames in a row with a vehicle we are about to pass, by side
    self.traffic_hold = {-1: 0, 1: 0}  # frames left in which it still counts

  def _update_lane(self, v_ego: float, model) -> None:
    self.hold = max(0, self.hold - 1)
    clear = False
    if len(model.laneLines) >= 4:
      left, right = model.laneLines[1], model.laneLines[2]
      width = right.y[0] - left.y[0]
      ahead = v_ego * WIDENING_TIME
      widening = float(np.clip(np.interp(ahead, right.x, right.y) - np.interp(ahead, left.x, left.y) - width, -0.5, 1.0))
      self.widening += (widening - self.widening) * DT_MDL / (WIDENING_TAU + DT_MDL)
      if self.widening > WIDENING:
        self.hold = round(WIDENING_HOLD / DT_MDL)
      clear = min(model.laneLineProbs[1], model.laneLineProbs[2]) >= MIN_LINE_PROB and LANE_WIDTH[0] < width < LANE_WIDTH[1]
    if clear:
      offset = -(left.y[0] + right.y[0]) / 2
      self.position = offset
      self.offset = offset if self.offset is None else self.offset + (offset - self.offset) * DT_MDL / (OFFSET_TAU + DT_MDL)
      self.lost = 0
    else:
      self.lost += 1
      if self.lost > LINES_LOST_TIME / DT_MDL:
        self.offset = None
        self.position = 0.0

  def _update_traffic(self, v_ego: float, model, tracks) -> None:
    found = set()
    if len(model.laneLines) >= 4:
      left, right = model.laneLines[1], model.laneLines[2]
      for track in tracks:
        near = track.dRel < TRAFFIC_NEAR or track.dRel < min(-track.vRel * TRAFFIC_TIME, TRAFFIC_RANGE)
        if near and v_ego + track.vRel > TRAFFIC_SPEED:
          x = track.dRel + RADAR_TO_CAMERA
          y = -track.yRel - (np.interp(x, left.x, left.y) + np.interp(x, right.x, right.y)) / 2
          if TRAFFIC_LANE[0] < abs(y) < TRAFFIC_LANE[1]:
            found.add(1 if y > 0 else -1)
    for side in (-1, 1):
      self.traffic_seen[side] = self.traffic_seen[side] + 1 if side in found else 0
      if self.traffic_seen[side] >= round(TRAFFIC_SEEN / DT_MDL):
        self.traffic_hold[side] = round(TRAFFIC_HOLD / DT_MDL)
      else:
        self.traffic_hold[side] = max(0, self.traffic_hold[side] - 1)

  def update(self, allowed: bool, v_ego: float, model, left_blocked: bool = False, right_blocked: bool = False, tracks=()) -> float:
    """Call once per model frame. Returns the curvature to add to the model's request, positive to the right."""
    self._update_lane(v_ego, model)
    self._update_traffic(v_ego, model, tracks)
    yaw = model.orientation
    if len(yaw.z) > 0:
      start, end = np.interp(BEND_WINDOW, yaw.t, yaw.z)  # rad
      yaw_rate = float(end - start) / (BEND_WINDOW[1] - BEND_WINDOW[0])
      self.bend += (yaw_rate / max(v_ego, MIN_SPEED) - self.bend) * DT_MDL / (BEND_TAU + DT_MDL)
    side = 1 if self.bend > 0 else -1
    weight = float(np.interp(abs(self.bend), CURVATURE_BP[side], (0.0, 1.0)))

    target, rate = 0.0, RATE
    if self.offset is not None and weight > 0:
      inside = side * self.offset
      if self.lost == 0 and allowed:
        change = ADJUST * weight * (inside - float(np.clip(inside, *COMFORT))) * DT_MDL
        self.level[side] = float(np.clip(self.level[side] + change, 0.0, MAX_ACCEL))
      target = -side * weight * self.level[side] * float(np.interp(inside, (-PAST, 0.0), (0.0, 1.0)))

    # Nobody is steered towards a car next to us, or on when already off to that side. After a change of bends the request can still
    # be the one of the last bend, so both are looked at.
    for accel in (self.accel, target):
      blocked = (accel > 0 and right_blocked) or (accel < 0 and left_blocked)
      if not allowed or v_ego < MIN_SPEED or self.hold > 0 or blocked or accel * self.position > abs(accel) * PAST:
        target, rate = 0.0, RATE_RELEASE
        break
      if (accel > 0 and self.traffic_hold[1] > 0) or (accel < 0 and self.traffic_hold[-1] > 0):
        target, rate = 0.0, RATE_TRAFFIC

    self.accel = float(np.clip(target, self.accel - rate * DT_MDL, self.accel + rate * DT_MDL))
    return self.accel / max(v_ego, MIN_SPEED) ** 2
