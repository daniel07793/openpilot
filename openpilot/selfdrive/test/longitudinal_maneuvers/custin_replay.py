"""Custin experiments with independent solver state. This planner never publishes."""
from math import isfinite

import numpy as np

from opendbc.car.hyundai.values import CAR
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import T_IDXS, get_T_FOLLOW
from openpilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlanner
from openpilot.selfdrive.controls.lib.custin_lead import LeadFrame, read_frame
from openpilot.selfdrive.modeld.constants import ModelConstants


class LeadHistory:
  def __init__(self):
    self.last: LeadFrame | None = None
    self.trend_frames = 0
    self.speed_frames = 0

  def reset(self):
    self.last = None
    self.trend_frames = 0
    self.speed_frames = 0

  def observe(self, frame: LeadFrame | None, filtered: float, wheel: float, previous: float) -> tuple[bool, float]:
    """Return eligibility for vision fusion and the bounded speed correction, in m/s."""
    if frame is None or not frame.matches() or not all(map(isfinite, (filtered, wheel, previous))):
      self.reset()
      return False, 0.
    last = self.last
    if last and (last.track != frame.track or not 0 < frame.timestamp_ns - last.timestamp_ns < 80_000_000 or
                 frame.radar_ns <= last.radar_ns):
      self.reset()
    self.last = frame
    vel, acc = frame.velocity, frame.accel
    trend = (frame.speed > 2 and frame.ego > 3 and frame.ego_drop > 1 and frame.model_request < -0.1 and
             vel[0] - vel[1] > 0.36 and vel[0] - vel[2] > 1.4 and vel[1] < frame.speed and acc[1] < -0.3 and acc[2] < -0.25)
    self.trend_frames = self.trend_frames + 1 if trend else 0
    conflict = (self.trend_frames >= 4 and frame.acceleration > 0.1 and frame.acceleration - acc[0] > 0.3 and
                previous < 0 and frame.distance < 1.65 * frame.ego)

    # Test partial correction only on a closing, moving target with a corroborated slowdown.
    error = frame.ego - filtered
    closing = (trend and frame.ego > 8 and frame.speed > 4 and frame.ego - frame.speed > 0.5 and
               frame.distance < 1.65 * frame.ego and previous < -0.1 and error > 0.30 and abs(wheel - frame.ego) < 0.2)
    self.speed_frames = self.speed_frames + 1 if closing else 0
    return conflict, min(0.25, 0.5 * error) if self.speed_frames >= 4 else 0.


def forecast(trajectory: np.ndarray, frame: LeadFrame) -> np.ndarray:
  """Keep the radar anchor and never move a predicted obstacle farther away."""
  if not frame.matches() or trajectory.shape != (len(T_IDXS), 2) or not np.isfinite(trajectory).all():
    return trajectory
  origin = trajectory[0, 1]
  change = np.interp(T_IDXS, ModelConstants.LEAD_T_IDXS, frame.velocity) - frame.velocity[0]
  vision = origin + change + (frame.velocity[0] - origin) * np.minimum(T_IDXS / 2., 1.)
  weight = 1. - (frame.sigma / 3.) ** 2
  delta = np.clip((vision - trajectory[:, 1]) * weight, -1.5 * T_IDXS, 0.)
  result = trajectory.copy()
  result[:, 1] = np.maximum(0., trajectory[:, 1] + delta)
  x = trajectory[0, 0] + np.cumsum(result[:, 1] * np.diff(T_IDXS, prepend=0.))
  result[:, 0] = np.minimum(trajectory[:, 0], x)
  return result


class CustinReplayPlanner(LongitudinalPlanner):
  def __init__(self, CP, CP_SP, *, use_forecast=False, correct_speed=False, follow=None, **kwargs):
    if CP.carFingerprint != CAR.HYUNDAI_CUSTIN_1ST_GEN or not CP.openpilotLongitudinalControl or CP.radarUnavailable:
      raise ValueError("Expected a Custin recording with radar and openpilot longitudinal control")
    if follow is not None and follow not in (1., 1.1, 1.25, 1.45):
      raise ValueError("Unknown recording follow time")
    super().__init__(CP, CP_SP, **kwargs)
    self.use_forecast = use_forecast
    self.correct_speed = correct_speed
    self.follow = follow
    self.history = LeadHistory()
    self.forecast_active = False
    self.correction = 0.
    self.filtered = 0.

  def _update_mpc(self, sm, personality):
    radar, model = sm['radarState'], sm['modelV2']
    frame = read_frame(sm, sm.logMonoTime.get('longitudinalPlan', 0))
    self.filtered = self.v_desired_filter.x
    conflict, correction = self.history.observe(frame, self.filtered, sm['carState'].vEgoRaw, self.output_a_target)
    self.correction = correction if self.correct_speed else 0.
    self.mpc.set_cur_state(self.filtered + self.correction, self.output_a_target)

    def model_lead(index):
      if index < len(model.leadsV3):
        lead = model.leadsV3[index]
        if len(lead.a) == len(ModelConstants.LEAD_T_IDXS) and all(map(isfinite, lead.a)):
          return lead
      return None

    first = self.mpc.process_lead(model_lead(0), radar.leadOne)
    second = self.mpc.process_lead(model_lead(1), radar.leadTwo)
    self.forecast_active = self.use_forecast and conflict
    if self.forecast_active and frame is not None:
      first = forecast(first, frame)
    self.mpc.solve_leads(first, second, radar, get_T_FOLLOW(personality) if self.follow is None else self.follow)

  def publish(self, sm, pm):
    raise RuntimeError("Custin replay results cannot be published")

  def publish_longitudinal_plan_sp(self, sm, pm):
    raise RuntimeError("Custin replay results cannot be published")
