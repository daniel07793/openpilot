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
STOP_GAP = 2.5  # m, where the owner stops behind another car. 1 to 3.5 m is acceptable.


# Stopping behind a standing car
EASE_MAX = 0.6  # m/s^2, relative to the planner's own request
EASE_RATE = 0.8  # m/s^3
EASE_DELAY = 0.6  # s until a changed request shows in the car's deceleration
EASE_MARGIN = 0.1  # m/s^2 kept on top of what stopping at STOP_GAP needs
EASE_AGREE = 0.4  # m/s^2, a model braking this much harder than the lead requires has another reason
EASE_FLOOR = -0.2  # m/s^2, never ask for less braking than this

# Braking in time for a standing car that came into view late
EARLY_GAP = 3.0  # m, the stop this braking aims for
EARLY_DELAY = 0.65  # s until a changed request shows in the car's deceleration, measured on the recorded drives
EARLY_MIN_DECEL = 1.2  # m/s^2 needed to stop at EARLY_GAP, anything gentler is left to the planner
EARLY_KEEP_DECEL = 1.0  # m/s^2, once it acts
EARLY_MAX_DECEL = 3.0  # m/s^2, more than this only when the planner asks for it
EARLY_RATE = 4.0  # m/s^3
EARLY_MIN_SPEED = 2.5  # m/s
EARLY_MAX_DIST = 70.  # m
EARLY_LEAD_SPEED = 2.  # m/s, the radar's speed of a standing car is a little off in a bend
EARLY_FRAMES = 3  # in a row


def eligible_car(cp) -> bool:
  return cp.carFingerprint == CAR.HYUNDAI_CUSTIN_1ST_GEN and cp.openpilotLongitudinalControl and not cp.radarUnavailable


def in_control(sm) -> bool:
  cs, cc, controls = sm['carState'], sm['carControl'], sm['controlsState']
  return (cc.longActive and not cc.cruiseControl.override and controls.longControlState != LongCtrlState.off
          and not controls.forceDecel and cs.canValid and cs.gearShifter == car.CarState.GearShifter.drive
          and not (cs.brakePressed or cs.gasPressed or cs.standstill) and cs.vCruise != V_CRUISE_UNSET
          and isfinite(cs.vEgo) and cs.vEgo >= 0. and hasattr(sm, 'all_checks')
          and sm.all_checks(['carState', 'carControl', 'controlsState', 'radarState', 'modelV2']))


class CustinStopGap:
  """Ease the last meters behind a standing car that would otherwise be stopped further away than STOP_GAP.
  A stop that already ends at or inside STOP_GAP is left alone, and any doubt about the lead returns the planner's request at once."""
  def __init__(self, cp):
    self.enabled = eligible_car(cp)
    self.reset()

  def reset(self):
    self.track = -1
    self.samples = 0
    self.ease = 0.

  def _standing_lead(self, sm) -> bool:
    if not in_control(sm) or sm['controlsState'].longControlState != LongCtrlState.pid:
      return False
    lead, model = sm['radarState'].leadOne, sm['modelV2']
    if not (lead.present and lead.radar and lead.radarTrackId >= 0 and lead.modelProb > 0.8 and abs(lead.vLead) < 0.6
            and STOP_GAP < lead.dRel < 15. and model.leadsV3):
      return False
    vision = model.leadsV3[0]
    return bool(vision.prob > 0.8 and vision.x and vision.v and abs(vision.v[0]) < 1.5
                and abs(vision.x[0] - RADAR_TO_CAMERA - lead.dRel) < max(2., 0.2 * lead.dRel))

  def update(self, sm, target: float, mpc: float, e2e: float, fcw: bool, dt: float) -> float:
    """target is the lowest of the planner's candidates. The result is never lower than it."""
    if not self.enabled:
      return target
    cs = sm['carState']
    other_reason = fcw or target < min(mpc, e2e) or e2e < mpc - EASE_AGREE
    if other_reason or cs.standstill or cs.vEgo > 25. * CV.KPH_TO_MS or target >= EASE_FLOOR or not self._standing_lead(sm):
      self.reset()
      return target
    lead = sm['radarState'].leadOne
    if lead.radarTrackId != self.track:
      self.reset()
      self.track = lead.radarTrackId
    self.samples += 1
    if self.samples < 10:
      return target

    # The car keeps its present deceleration until a new request arrives
    decel = max(0., -cs.aEgo)
    t = min(EASE_DELAY, cs.vEgo / decel) if decel > 0.1 else EASE_DELAY
    room = lead.dRel - (cs.vEgo - decel * t / 2.) * t - STOP_GAP
    if room < 0.1:
      self.ease = 0.
      return target
    needed = max(0., cs.vEgo - decel * t) ** 2 / (2. * room) + EASE_MARGIN
    self.ease = min(self.ease + EASE_RATE * dt, EASE_MAX, max(0., min(-needed, EASE_FLOOR) - target))
    return target + self.ease


class CustinEarlyStop:
  """Ask at once for the braking that stopping behind a standing car needs, instead of building it up over seconds.
  Radar and camera both have to see the car standing. The result is never higher than the planner's request, and any doubt returns that request."""
  def __init__(self, cp):
    self.enabled = eligible_car(cp)
    self.reset()

  def reset(self):
    self.track = -1
    self.samples = 0
    self.extra = 0.

  def _standing_lead(self, sm) -> bool:
    if not in_control(sm) or sm['controlsState'].longControlState != LongCtrlState.pid:
      return False
    lead, model = sm['radarState'].leadOne, sm['modelV2']
    if not (lead.present and lead.radar and lead.radarTrackId >= 0 and lead.modelProb > 0.5 and abs(lead.vLead) < EARLY_LEAD_SPEED
            and EARLY_GAP < lead.dRel < EARLY_MAX_DIST and model.leadsV3):
      return False
    vision = model.leadsV3[0]
    return bool(vision.prob > 0.5 and vision.x and vision.v and abs(vision.v[0]) < EARLY_LEAD_SPEED
                and abs(vision.x[0] - RADAR_TO_CAMERA - lead.dRel) < max(3., 0.15 * lead.dRel))

  def update(self, sm, target: float, dt: float) -> float:
    """target is the lowest of the planner's candidates. The result is never higher than it."""
    if not self.enabled:
      return target
    cs = sm['carState']
    if cs.vEgo < EARLY_MIN_SPEED or not isfinite(cs.aEgo) or not self._standing_lead(sm):
      self.reset()
      return target
    lead = sm['radarState'].leadOne
    if lead.radarTrackId != self.track:
      self.reset()
      self.track = lead.radarTrackId
    self.samples += 1
    if self.samples < EARLY_FRAMES:
      return target

    # The car keeps its present deceleration until a new request arrives
    decel = max(0., -cs.aEgo)
    speed = max(0., cs.vEgo - decel * EARLY_DELAY)
    room = lead.dRel - (cs.vEgo + speed) / 2. * EARLY_DELAY - EARLY_GAP
    closing = max(0., speed - max(0., min(lead.vLead, sm['modelV2'].leadsV3[0].v[0])))
    needed = closing ** 2 / (2. * max(room, 0.5))
    if needed < (EARLY_KEEP_DECEL if self.extra > 0. else EARLY_MIN_DECEL):
      needed = 0.
    self.extra = min(self.extra + EARLY_RATE * dt, max(0., target + min(needed, EARLY_MAX_DECEL)))
    return target - self.extra


class CustinBraking:
  def __init__(self, cp):
    eligible = eligible_car(cp)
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
    return (self.v50 or self.profile) and in_control(sm)

  def initial_speed(self, sm, filtered: float) -> float:
    if self.v50 and self.active(sm) and sm['controlsState'].longControlState == LongCtrlState.pid:
      # Hand back to the stock estimator before stopping. A measured speed
      # below the filtered value otherwise reduces braking near standstill.
      speed = sm['carState'].vEgo
      fraction = 0.2 * min(1., max(0., (speed * CV.MS_TO_KPH - 2.) / 2.))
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
