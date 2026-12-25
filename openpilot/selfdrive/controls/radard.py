#!/usr/bin/env python3
import math
import numpy as np
from collections import deque
from typing import Any

import capnp
from openpilot.cereal import messaging, log, custom
from opendbc.car.structs import car
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL, Priority, config_realtime_process
from openpilot.common.swaglog import cloudlog
from openpilot.common.simple_kalman import KF1D

from opendbc.car import structs
from opendbc.car.hyundai.values import HyundaiFlags
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP


# Default lead acceleration decay set to 50% at 1s
_LEAD_ACCEL_TAU = 1.5

# radar tracks
SPEED, ACCEL = 0, 1     # Kalman filter states enum

# stationary qualification parameters
V_EGO_STATIONARY = 4.   # no stationary object flag below this speed

RADAR_TO_CAMERA = 1.52  # RADAR is ~ 1.5m ahead from center of mesh frame

# The camera can place a lead up to half as far again as it is, mostly at night. A radar object it has
# already confirmed is then given up for one further away, or for the camera's own distance.
HOLD_MIN_RATIO = 0.6  # of the camera's distance
HOLD_MIN_DIST = 6.  # m, difference that is always accepted
HOLD_MAX_LAT = 1.  # m
HOLD_MAX_SPEED = 3.  # m/s
LEAD_BRAKE = 2.5  # m/s^2, how hard the planner expects a lead to stop

# Behind a bend the camera can take until the last 20 m to be sure of a standing car that the radar has long seen.
# Such an object is followed early if it is where the car is steering to and the camera has a first idea of it.
PATH_MIN_PROB = 0.1  # camera's lead, which takes over above 0.5
PATH_MIN_SPEED = 4.  # m/s, below this the low speed lead does the same without the camera
PATH_MAX_DIST = 70.  # m
PATH_MAX_LAT = 1.2  # m from the path of the present steering angle
PATH_LAT_SLOPE = 0.035  # m per m of distance, the steering angle tells less about the road further ahead
PATH_MAX_LEAD_SPEED = 2.  # m/s, the radar's speed of a standing object is a little off in a bend
PATH_MIN_DECEL = 1.  # m/s^2 needed to stop PATH_STOP_DIST behind it, anything less can wait for the camera
PATH_STOP_DIST = 4.  # m
PATH_FRAMES = 3  # in a row
# once followed
PATH_KEEP_LAT = 0.6  # m further from the path
PATH_KEEP_PROB = 0.05

# Something that was followed and now stands in front, such as a scooter at the edge of the lane, stays the lead for as
# long as it is in the way of the car. The camera likes to go on to the car further ahead, which leaves room to run into it.
BLOCK_MAX_DIST = 15.  # m
BLOCK_MAX_LAT = 1.3  # m from the path of the present steering angle, half the width of the car and of a scooter
BLOCK_MAX_SPEED = 2.  # m/s

# With one vehicle behind another, the camera's lead slows down before it is clear that it means the standing one. That
# one is then given to the planner as well, next to the one that is followed.
NEXT_MAX_LAT = 1.2  # m from the path of the present steering angle
NEXT_MIN_SLOWER = 1.  # m/s, how much slower than the followed one the camera's lead has to be
NEXT_FRAMES = 3  # in a row

# When the camera places its lead too far away for the radar object that it means, that object is given to the planner as
# well. It has to be on the path, slower than the car and where the camera sees its lead across the lane.
NEAR_MIN_RATIO = 0.6  # of the camera's distance
NEAR_MIN_DIST = 5.  # m nearer than the followed one
NEAR_MAX_DIST = 70.  # m
NEAR_MAX_LAT = 0.9  # m from the path of the present steering angle
NEAR_MAX_CAMERA_LAT = 1.  # m from the camera's lead
NEAR_MIN_SLOWER = 2.  # m/s, how much slower than the car the object and the camera's lead have to be
NEAR_MAX_FASTER = 7.  # m/s, how much faster than the camera's lead the object may be
NEAR_FRAMES = 4  # in a row


class KalmanParams:
  def __init__(self, dt: float):
    # Lead Kalman Filter params, calculating K from A, C, Q, R requires the control library.
    # hardcoding a lookup table to compute K for values of radar_ts between 0.01s and 0.2s
    assert dt > .01 and dt < .2, "Radar time step must be between .01s and 0.2s"
    self.A = [[1.0, dt], [0.0, 1.0]]
    self.C = [1.0, 0.0]
    #Q = np.matrix([[10., 0.0], [0.0, 100.]])
    #R = 1e3
    #K = np.matrix([[ 0.05705578], [ 0.03073241]])
    dts = [i * 0.01 for i in range(1, 21)]
    K0 = [0.12287673, 0.14556536, 0.16522756, 0.18281627, 0.1988689,  0.21372394,
          0.22761098, 0.24069424, 0.253096,   0.26491023, 0.27621103, 0.28705801,
          0.29750003, 0.30757767, 0.31732515, 0.32677158, 0.33594201, 0.34485814,
          0.35353899, 0.36200124]
    K1 = [0.29666309, 0.29330885, 0.29042818, 0.28787125, 0.28555364, 0.28342219,
          0.28144091, 0.27958406, 0.27783249, 0.27617149, 0.27458948, 0.27307714,
          0.27162685, 0.27023228, 0.26888809, 0.26758976, 0.26633338, 0.26511557,
          0.26393339, 0.26278425]
    self.K = [[np.interp(dt, dts, K0)], [np.interp(dt, dts, K1)]]


class Track:
  def __init__(self, identifier: int, v_lead: float, kalman_params: KalmanParams):
    self.identifier = identifier
    self.cnt = 0
    self.aLeadTau = FirstOrderFilter(_LEAD_ACCEL_TAU, 0.45, DT_MDL)
    self.K_A = kalman_params.A
    self.K_C = kalman_params.C
    self.K_K = kalman_params.K
    self.kf = KF1D([[v_lead], [0.0]], self.K_A, self.K_C, self.K_K)

  def update(self, d_rel: float, y_rel: float, v_rel: float, v_lead: float):
    # relative values, copy
    self.dRel = d_rel   # LONG_DIST
    self.yRel = y_rel   # -LAT_DIST
    self.vRel = v_rel   # REL_SPEED
    self.vLead = v_lead

    # computed velocity and accelerations
    if self.cnt > 0:
      self.kf.update(self.vLead)

    self.vLeadK = float(self.kf.x[SPEED][0])
    self.aLeadK = float(self.kf.x[ACCEL][0])

    # Learn if constant acceleration
    if abs(self.aLeadK) < 0.5:
      self.aLeadTau.x = _LEAD_ACCEL_TAU
    else:
      self.aLeadTau.update(0.0)

    self.cnt += 1

  def get_RadarState(self, model_prob: float = 0.0):
    return {
      "dRel": float(self.dRel),
      "yRel": float(self.yRel),
      "vRel": float(self.vRel),
      "vLead": float(self.vLead),
      "vLeadK": float(self.vLeadK),
      "aLeadK": float(self.aLeadK),
      "aLeadTau": float(self.aLeadTau.x),
      "present": True,
      "modelProb": model_prob,
      "radar": True,
      "radarTrackId": self.identifier,
    }

  def potential_low_speed_lead(self, v_ego: float):
    # stop for stuff in front of you and low speed, even without model confirmation
    # Radar points closer than 0.75, are almost always glitches on toyota radars
    return abs(self.yRel) < 1.0 and (v_ego < V_EGO_STATIONARY) and (0.75 < self.dRel < 25)

  def __str__(self):
    ret = f"x: {self.dRel:4.1f}  y: {self.yRel:4.1f}  v: {self.vRel:4.1f}  a: {self.aLeadK:4.1f}"
    return ret


def laplacian_pdf(x: float, mu: float, b: float):
  b = max(b, 1e-4)
  return math.exp(-abs(x-mu)/b)


def match_vision_to_track(v_ego: float, lead: capnp._DynamicStructReader, tracks: dict[int, Track]):
  offset_vision_dist = lead.x[0] - RADAR_TO_CAMERA

  def prob(c):
    prob_d = laplacian_pdf(c.dRel, offset_vision_dist, lead.xStd[0])
    prob_y = laplacian_pdf(c.yRel, -lead.y[0], lead.yStd[0])
    prob_v = laplacian_pdf(c.vRel + v_ego, lead.v[0], lead.vStd[0])

    # This isn't exactly right, but it's a good heuristic
    return prob_d * prob_y * prob_v

  track = max(tracks.values(), key=prob)

  # if no 'sane' match is found return -1
  # stationary radar points can be false positives
  dist_sane = abs(track.dRel - offset_vision_dist) < max([(offset_vision_dist)*.25, 5.0])
  vel_sane = (abs(track.vRel + v_ego - lead.v[0]) < 10) or (v_ego + track.vRel > 3)
  if dist_sane and vel_sane:
    return track
  else:
    return None


def hold_track(lead: capnp._DynamicStructReader, held: Track | None, matched: Track | None) -> Track | None:
  """Keep following a confirmed object while the camera's lead still fits it. Never to brake less."""
  vision_dist = lead.x[0] - RADAR_TO_CAMERA
  if held is None or held is matched or held.dRel <= 0.:
    return matched

  # a slower lead can need more room than a nearer one, so compare where each would come to a stop
  dist, speed = (vision_dist, lead.v[0]) if matched is None else (matched.dRel, matched.vLead)
  if held.dRel >= dist or held.dRel + held.vLead ** 2 / (2 * LEAD_BRAKE) > dist + speed ** 2 / (2 * LEAD_BRAKE):
    return matched

  # in a bend the lateral offset grows with the square of the distance
  y_lead = -lead.y[0] * min(1., held.dRel / max(vision_dist, 1.)) ** 2
  fits = (held.dRel > min(HOLD_MIN_RATIO * vision_dist, vision_dist - HOLD_MIN_DIST)
          and abs(held.yRel - y_lead) < HOLD_MAX_LAT and abs(held.vLead - lead.v[0]) < HOLD_MAX_SPEED)
  return held if fits else matched


def path_offset(track: Track, curvature: float) -> float:
  """How far an object is to the left of where the car is steering to. Curvature is positive to the right."""
  return track.yRel + curvature * (track.dRel + RADAR_TO_CAMERA) ** 2 / 2.


class StandingLead:
  """Finds a standing radar object on the path of the present steering angle before the camera confirms it."""
  def __init__(self):
    self.reset()

  def reset(self):
    self.counts: dict[int, int] = {}
    self.track_id = -1

  def _fits(self, track: Track, v_ego: float, curvature: float, lead: capnp._DynamicStructReader, lead_prob: float) -> bool:
    keep = track.identifier == self.track_id
    vision_dist = lead.x[0] - RADAR_TO_CAMERA
    max_lat = max(PATH_MAX_LAT, PATH_LAT_SLOPE * track.dRel) + (PATH_KEEP_LAT if keep else 0.)
    if not (0. < track.dRel < PATH_MAX_DIST and abs(track.vLead) < PATH_MAX_LEAD_SPEED and
            lead_prob > (PATH_KEEP_PROB if keep else PATH_MIN_PROB) and
            abs(track.dRel - vision_dist) < max(vision_dist * .25, 5.) and
            abs(path_offset(track, curvature)) < max_lat):
      return False
    return keep or v_ego ** 2 / (2. * max(track.dRel - PATH_STOP_DIST, 1.)) > PATH_MIN_DECEL

  def update(self, v_ego: float, curvature: float | None, lead: capnp._DynamicStructReader, lead_prob: float,
             tracks: dict[int, Track]) -> Track | None:
    if curvature is None or v_ego < PATH_MIN_SPEED:
      self.reset()
      return None
    self.counts = {i: self.counts.get(i, 0) + 1 for i, t in tracks.items() if self._fits(t, v_ego, curvature, lead, lead_prob)}
    ready = [tracks[i] for i, count in self.counts.items() if count >= PATH_FRAMES]
    track = min(ready, key=lambda t: t.dRel, default=None)
    self.track_id = -1 if track is None else track.identifier
    return track


class BlockingLead:
  """Remembers which objects were followed with the camera's confirmation and finds the nearest that stands in the way."""
  def __init__(self):
    self.followed: set[int] = set()

  def update(self, curvature: float | None, lead: dict[str, Any], tracks: dict[int, Track]) -> Track | None:
    """lead is the one that would be used otherwise. The result is always nearer than it."""
    if lead['present'] and lead['radar'] and lead['modelProb'] > .5:
      self.followed.add(lead['radarTrackId'])
    self.followed &= tracks.keys()
    if curvature is None:
      return None
    blocking = [t for t in (tracks[i] for i in self.followed) if 0. < t.dRel < BLOCK_MAX_DIST and abs(t.vLead) < BLOCK_MAX_SPEED
                and abs(path_offset(t, curvature)) < BLOCK_MAX_LAT]
    track = min(blocking, key=lambda t: t.dRel, default=None)
    return track if track is not None and (not lead['present'] or track.dRel < lead['dRel']) else None


class NextLead:
  """Finds the standing object that the camera's lead is turning into while a moving one is still followed."""
  def __init__(self):
    self.counts: dict[int, int] = {}

  def update(self, curvature: float | None, lead_msg: capnp._DynamicStructReader, lead: dict[str, Any],
             tracks: dict[int, Track]) -> Track | None:
    fits = []
    if (curvature is not None and lead['present'] and lead['radar'] and lead['modelProb'] > .5 and
        lead['vLead'] > PATH_MAX_LEAD_SPEED and lead_msg.v[0] < lead['vLead'] - NEXT_MIN_SLOWER):
      vision_dist = lead_msg.x[0] - RADAR_TO_CAMERA
      fits = [i for i, t in tracks.items() if i != lead['radarTrackId'] and 0. < t.dRel < PATH_MAX_DIST and
              abs(t.vLead) < PATH_MAX_LEAD_SPEED and abs(t.dRel - vision_dist) < max(vision_dist * .25, 5.) and
              abs(path_offset(t, curvature)) < NEXT_MAX_LAT]
    self.counts = {i: self.counts.get(i, 0) + 1 for i in fits}
    return min((tracks[i] for i, count in self.counts.items() if count >= NEXT_FRAMES), key=lambda t: t.dRel, default=None)


class NearerLead:
  """Finds the moving radar object that the camera means but places too far away. Standing ones are left to the others."""
  def __init__(self):
    self.counts: dict[int, int] = {}

  def _fits(self, track: Track, v_ego: float, curvature: float, lead_msg: capnp._DynamicStructReader) -> bool:
    vision_dist = lead_msg.x[0] - RADAR_TO_CAMERA
    # the camera is right about the direction of its lead, or it puts it on the bend of the road at the wrong distance
    ratio = track.dRel / max(vision_dist, 1.)
    camera_lat = min(abs(track.yRel + lead_msg.y[0] * ratio), abs(track.yRel + lead_msg.y[0] * ratio ** 2))
    return (NEAR_MIN_RATIO * vision_dist < track.dRel < min(vision_dist, NEAR_MAX_DIST) and
            PATH_MAX_LEAD_SPEED < track.vLead < min(v_ego - NEAR_MIN_SLOWER, lead_msg.v[0] + NEAR_MAX_FASTER) and
            abs(path_offset(track, curvature)) < NEAR_MAX_LAT and camera_lat < NEAR_MAX_CAMERA_LAT)

  def update(self, v_ego: float, curvature: float | None, lead_msg: capnp._DynamicStructReader, lead: dict[str, Any],
             tracks: dict[int, Track]) -> Track | None:
    fits = []
    if (curvature is not None and v_ego > PATH_MIN_SPEED and lead['present'] and lead['modelProb'] > .5 and
        lead_msg.v[0] < v_ego - NEAR_MIN_SLOWER):
      fits = [i for i, t in tracks.items() if i != lead['radarTrackId'] and 0. < t.dRel < lead['dRel'] - NEAR_MIN_DIST and
              self._fits(t, v_ego, curvature, lead_msg)]
    self.counts = {i: self.counts.get(i, 0) + 1 for i in fits}
    return min((tracks[i] for i, count in self.counts.items() if count >= NEAR_FRAMES), key=lambda t: t.dRel, default=None)


def stop_distance(lead: dict[str, Any]) -> float:
  """Where a lead that brakes comes to a stop."""
  return lead['dRel'] + max(lead['vLead'], 0.) ** 2 / (2 * LEAD_BRAKE)


def get_RadarState_from_vision(lead_msg: capnp._DynamicStructReader, v_ego: float, model_v_ego: float, lead_prob: float):
  lead_v_rel_pred = lead_msg.v[0] - model_v_ego
  return {
    "dRel": float(lead_msg.x[0] - RADAR_TO_CAMERA),
    "yRel": float(-lead_msg.y[0]),
    "vRel": float(lead_v_rel_pred),
    "vLead": float(v_ego + lead_v_rel_pred),
    "vLeadK": float(v_ego + lead_v_rel_pred),
    "aLeadK": float(lead_msg.a[0]),
    "aLeadTau": 0.3,
    "modelProb": float(lead_prob),
    "present": True,
    "radar": False,
    "radarTrackId": -1,
  }


def get_lead(v_ego: float, ready: bool, tracks: dict[int, Track], lead_msg: capnp._DynamicStructReader,
             model_v_ego: float, lead_prob: float, CP: structs.CarParams, CP_SP: structs.CarParamsSP,
             low_speed_override: bool = True, held: Track | None = None, standing: Track | None = None) -> dict[str, Any]:
  # Determine leads, this is where the essential logic happens
  if len(tracks) > 0 and ready and lead_prob > .5:
    track = hold_track(lead_msg, held, match_vision_to_track(v_ego, lead_msg, tracks))
  else:
    track = None

  lead_dict = {'present': False}
  if track is not None:
    lead_dict = track.get_RadarState(lead_prob)
    lead_dict = get_custom_yrel(CP, CP_SP, lead_dict, lead_msg)
  elif (track is None) and ready and (lead_prob > .5):
    lead_dict = get_RadarState_from_vision(lead_msg, v_ego, model_v_ego, lead_prob)
  elif standing is not None:
    lead_dict = standing.get_RadarState(lead_prob)

  if low_speed_override:
    low_speed_tracks = [c for c in tracks.values() if c.potential_low_speed_lead(v_ego)]
    if len(low_speed_tracks) > 0:
      closest_track = min(low_speed_tracks, key=lambda c: c.dRel)

      # Only choose new track if it is actually closer than the previous one
      if (not lead_dict['present']) or (closest_track.dRel < lead_dict['dRel']):
        lead_dict = closest_track.get_RadarState()

  return lead_dict


def get_custom_yrel(CP: structs.CarParams, CP_SP: structs.CarParamsSP, lead_dict: dict[str, Any],
                    lead_msg: capnp._DynamicStructReader) -> dict[str, Any]:
  if CP.brand == "hyundai" and (CP_SP.flags & HyundaiFlagsSP.ENHANCED_SCC or
                                CP.flags & (HyundaiFlags.CANFD_CAMERA_SCC | HyundaiFlags.CAMERA_SCC)):
    lead_dict['yRel'] = float(-lead_msg.y[0])

  return lead_dict


class RadarD:
  def __init__(self, CP: structs.CarParams, CP_SP: structs.CarParams, delay: float = 0.0):
    self.CP = CP
    self.CP_SP = CP_SP

    self.current_time = 0.0
    self.tracks: dict[int, Track] = {}
    self.kalman_params = KalmanParams(DT_MDL)
    self.lead_prob_filters = [FirstOrderFilter(0.0, 0.2, DT_MDL) for _ in range(2)]

    self.v_ego = 0.0
    self.v_ego_hist = deque([0.0], maxlen=int(round(delay / DT_MDL))+1)
    self.last_v_ego_frame = -1

    self.radar_state: capnp._DynamicStructBuilder | None = None
    self.radar_state_valid = False

    self.ready = False

    # only where the radar gives every object an identity and a position across the lane
    self.hold_leads = bool(CP_SP.flags & HyundaiFlagsSP.RADAR_OBJECT_LIST) if CP.brand == "hyundai" else False
    self.held_ids = [-1, -1]
    self.standing_lead = StandingLead() if self.hold_leads else None
    self.blocking_lead = BlockingLead()
    self.next_lead = NextLead()
    self.nearer_lead = NearerLead()

  def _curvature(self, sm: messaging.SubMaster) -> float | None:
    """Curvature the car is steering. Without it radard works as before, so it is not part of all_checks."""
    if not (sm.seen.get('controlsState') and sm.alive['controlsState'] and sm.valid['controlsState']):
      return None
    curvature = sm['controlsState'].curvature
    return curvature if math.isfinite(curvature) else None

  def _held(self, i: int) -> Track | None:
    return self.tracks.get(self.held_ids[i]) if self.hold_leads else None

  def _add_nearer(self, curvature: float | None, leads_v3, leads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add objects that the choice of the camera's lead leaves out. Never to brake less."""
    one, two = leads
    # the planner moves a lead on with the camera's acceleration if it has a modelProb, so only when the camera sees it standing
    track = self.blocking_lead.update(curvature, one, self.tracks)
    if track is not None:
      return [track.get_RadarState(self.lead_prob_filters[0].x if leads_v3[0].v[0] < BLOCK_MAX_SPEED else 0.), two]

    for track in (self.next_lead.update(curvature, leads_v3[0], one, self.tracks),
                  self.nearer_lead.update(self.v_ego, curvature, leads_v3[0], one, self.tracks)):
      if track is not None:
        nearer = track.get_RadarState()
        if not two['present'] or two['radarTrackId'] == one['radarTrackId'] or stop_distance(nearer) < stop_distance(two):
          two = nearer
    return [one, two]

  def update(self, sm: messaging.SubMaster, rr: car.RadarData):
    self.ready = sm.seen['modelV2']

    if sm.recv_frame['carState'] != self.last_v_ego_frame:
      self.v_ego = sm['carState'].vEgo
      self.v_ego_hist.append(self.v_ego)
      self.last_v_ego_frame = sm.recv_frame['carState']

    ar_pts = {pt.trackId: [pt.dRel, pt.yRel, pt.vRel] for pt in rr.points}

    # *** remove missing points from meta data ***
    for ids in list(self.tracks.keys()):
      if ids not in ar_pts:
        self.tracks.pop(ids, None)

    # *** compute the tracks ***
    for ids in ar_pts:
      rpt = ar_pts[ids]

      # align v_ego by a fixed time to align it with the radar measurement
      v_lead = rpt[2] + self.v_ego_hist[0]

      # create the track if it doesn't exist or it's a new track
      if ids not in self.tracks:
        self.tracks[ids] = Track(ids, v_lead, self.kalman_params)
      self.tracks[ids].update(rpt[0], rpt[1], rpt[2], v_lead)

    # *** publish radarState ***
    self.radar_state_valid = sm.all_checks()
    self.radar_state = log.RadarState.new_message()
    self.radar_state.mdMonoTime = sm.logMonoTime['modelV2']
    self.radar_state.radarErrors = rr.errors

    if len(sm['modelV2'].velocity.x):
      model_v_ego = sm['modelV2'].velocity.x[0]
    else:
      model_v_ego = self.v_ego
    leads_v3 = sm['modelV2'].leadsV3
    if len(leads_v3) > 1:
      for i in range(2):
        # Asymmetric filter on lead prob to keep lead when uncertain
        lead_prob = leads_v3[i].prob
        if lead_prob > self.lead_prob_filters[i].x:
          self.lead_prob_filters[i].x = lead_prob
        else:
          self.lead_prob_filters[i].update(lead_prob)

      standing = None
      curvature = self._curvature(sm) if self.hold_leads else None
      if self.standing_lead is not None and self.ready:
        standing = self.standing_lead.update(self.v_ego, curvature, leads_v3[0], self.lead_prob_filters[0].x, self.tracks)

      leads = [get_lead(self.v_ego, self.ready, self.tracks, leads_v3[i], model_v_ego, self.lead_prob_filters[i].x,
                        self.CP, self.CP_SP, low_speed_override=i == 0, held=self._held(i), standing=standing if i == 0 else None)
               for i in range(2)]
      for i, lead in enumerate(leads):
        if not lead['present']:
          self.held_ids[i] = -1
        elif lead['radar'] and lead['modelProb'] > .5:  # a low speed lead without the camera's confirmation is not held
          self.held_ids[i] = lead['radarTrackId']
      if self.hold_leads:
        leads = self._add_nearer(curvature, leads_v3, leads)
      self.radar_state.leadOne, self.radar_state.leadTwo = leads

  def publish(self, pm: messaging.PubMaster):
    assert self.radar_state is not None

    radar_msg = messaging.new_message("radarState")
    radar_msg.valid = self.radar_state_valid
    radar_msg.radarState = self.radar_state
    pm.send("radarState", radar_msg)


# fuses camera and radar data for best lead detection
def main() -> None:
  config_realtime_process(6, Priority.CTRL_LOW)

  # wait for stats about the car to come in from controls
  cloudlog.info("radard is waiting for CarParams")
  CP = messaging.log_from_bytes(Params().get("CarParams", block=True), car.CarParams)
  cloudlog.info("radard got CarParams")

  cloudlog.info("radard is waiting for CarParamsSP")
  CP_SP = messaging.log_from_bytes(Params().get("CarParamsSP", block=True), custom.CarParamsSP)
  cloudlog.info("radard got CarParamsSP")

  # *** setup messaging
  optional = ['controlsState']
  sm = messaging.SubMaster(['modelV2', 'carState', 'radarTracks'] + optional, poll='modelV2',
                           ignore_alive=optional, ignore_avg_freq=optional, ignore_valid=optional)
  pm = messaging.PubMaster(['radarState'])

  RD = RadarD(CP, CP_SP, CP.radarDelay)

  while 1:
    sm.update()

    RD.update(sm, sm['radarTracks'])
    RD.publish(pm)


if __name__ == "__main__":
  main()
