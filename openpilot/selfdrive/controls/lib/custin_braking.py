"""Opt-in Custin planner candidates. No actuator access or changes to the cruise integrator."""
import os
from math import isfinite

import numpy as np

from opendbc.car.hyundai.values import CAR
from opendbc.car.structs import car
from openpilot.common.constants import CV
from openpilot.common.hardware import PC
from openpilot.common.params import Params, UnknownKeyName
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.car.cruise import V_CRUISE_UNSET
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA

# Equal weight per manual stop, median of 0.5 s speed differences at the last
# downward crossing. Positive values are deceleration magnitudes in m/s^2.
SPEED_KPH = (2., 4., 6., 8., 10., 12., 14., 16., 18., 20., 22., 24.)
DECEL = (0.877, 0.986, 0.986, 1.119, 1.198, 1.201, 1.003, 1.225, 1.453, 1.220, 1.279, 1.477)
MAX_EXTRA = 0.20  # m/s^2, relative to this cycle's MPC candidate
EXTRA_RATE = 0.5  # m/s^3
STOP_GAP = 2.5  # m, used only for the supplemental deceleration estimate


class CustinBraking:
  def __init__(self, cp):
    eligible = cp.carFingerprint == CAR.HYUNDAI_CUSTIN_1ST_GEN and cp.openpilotLongitudinalControl and not cp.radarUnavailable
    # Latch both settings at planner startup. Only desktop replays use environment overrides.
    self.v50 = self.profile = False
    if eligible:
      params = Params()
      try:
        self.v50, self.profile = (
          self._setting(params, "CustinMpcV50", "CUSTIN_MPC_V50"),
          self._setting(params, "CustinBrakeProfile", "CUSTIN_BRAKE_PROFILE"),
        )
      except UnknownKeyName:
        cloudlog.warning("Custin braking settings unavailable in this Params build")
    self.reset()

  @staticmethod
  def _setting(params: Params, key: str, env: str) -> bool:
    if PC and env in os.environ:
      return os.environ[env] == "1"
    return params.get_bool(key)

  def reset(self):
    self.track = -1
    self.samples = 0
    self.timestamp = 0
    self.extra = 0.

  def active(self, sm) -> bool:
    if not (self.v50 or self.profile):
      return False
    cs, cc, controls = sm['carState'], sm['carControl'], sm['controlsState']
    return (cc.longActive and not cc.cruiseControl.override and controls.longControlState != LongCtrlState.off
            and not controls.forceDecel and cs.canValid and cs.gearShifter == car.CarState.GearShifter.drive
            and not (cs.brakePressed or cs.gasPressed or cs.standstill) and cs.vCruise != V_CRUISE_UNSET
            and isfinite(cs.vEgo) and cs.vEgo >= 0. and hasattr(sm, 'all_checks')
            and sm.all_checks(['carState', 'carControl', 'controlsState', 'radarState', 'modelV2']))

  def initial_speed(self, sm, filtered: float) -> float:
    if self.v50 and self.active(sm) and sm['controlsState'].longControlState == LongCtrlState.pid:
      # Hand back to the stock estimator before stopping. A measured speed
      # below the filtered value otherwise reduces braking near standstill.
      speed = sm['carState'].vEgo
      fraction = 0.5 * min(1., max(0., (speed * CV.MS_TO_KPH - 2.) / 2.))
      return filtered + fraction * (speed - filtered)
    return filtered

  def _confirmed_stop(self, sm) -> bool:
    if not self.active(sm) or sm['controlsState'].longControlState != LongCtrlState.pid:
      return False
    lead = sm['radarState'].leadOne
    model = sm['modelV2']
    if not (lead.present and lead.radar and lead.radarTrackId >= 0 and lead.modelProb > 0.8 and abs(lead.vLead) < 0.8
            and STOP_GAP < lead.dRel < 30. and model.leadsV3 and model.action.desiredAcceleration < -0.2):
      return False
    vision = model.leadsV3[0]
    if not (vision.prob > 0.8 and vision.x and vision.v and abs(vision.v[0] - lead.vLead) < 3.
            and abs(vision.x[0] - RADAR_TO_CAMERA - lead.dRel) < max(3., 0.12 * lead.dRel)):
      return False
    timestamp = sm.logMonoTime['modelV2']
    radar_ns = sm.logMonoTime['radarState']
    return timestamp > 0 and radar_ns > 0 and abs(timestamp - radar_ns) < 100_000_000

  def apply_profile(self, sm, target: float, dt: float) -> float:
    """Advance existing gentle braking only. Never soften a stronger MPC request."""
    if not self.profile:
      return target
    speed = sm['carState'].vEgo
    kph = speed * CV.MS_TO_KPH
    if not (SPEED_KPH[0] < kph < SPEED_KPH[-1] and target < -0.2 and self._confirmed_stop(sm)):
      self.reset()
      return target

    lead = sm['radarState'].leadOne
    timestamp = sm.logMonoTime['modelV2']
    if lead.radarTrackId != self.track or not 0 < timestamp - self.timestamp < 100_000_000:
      self.reset()
    self.track, self.timestamp = lead.radarTrackId, timestamp
    self.samples += 1
    if self.samples < 4:
      return target

    reference = float(np.interp(kph, SPEED_KPH, DECEL))
    required = speed ** 2 / (2. * (lead.dRel - STOP_GAP))
    # Taper at either edge of the measured speed range. A stronger existing
    # request or loss of confirmation immediately removes the extra term.
    taper = min(1., (kph - SPEED_KPH[0]) / 2., (SPEED_KPH[-1] - kph) / 2.)
    self.extra = min(self.extra + EXTRA_RATE * dt, MAX_EXTRA * taper, max(0., min(required, reference) + target))
    return target - self.extra
