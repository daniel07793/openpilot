"""Synchronized Custin radar and vision observations shared by diagnostics and replay."""
from dataclasses import dataclass
from math import isfinite

import numpy as np

from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA
from openpilot.selfdrive.modeld.constants import ModelConstants


@dataclass(frozen=True)
class LeadFrame:
  timestamp_ns: int
  radar_ns: int
  track: int
  distance: float
  speed: float
  acceleration: float
  ego: float
  ego_drop: float
  model_request: float
  probability: float
  position: float
  velocity: tuple[float, ...]
  accel: tuple[float, ...]
  sigma: float

  def matches(self) -> bool:
    values = (self.distance, self.speed, self.acceleration, self.ego, self.ego_drop, self.model_request,
              self.probability, self.position, self.sigma, *self.velocity, *self.accel)
    return (len(self.velocity) == len(self.accel) == len(ModelConstants.LEAD_T_IDXS) and all(map(isfinite, values)) and
            self.track >= 0 and self.radar_ns > 0 and abs(self.timestamp_ns - self.radar_ns) < 100_000_000 and
            0 < self.sigma < 2 and 0.8 < self.probability <= 1 and 0 < self.distance < 2.2 * self.ego and
            abs(self.position - RADAR_TO_CAMERA - self.distance) < max(3., 0.12 * self.distance) and
            abs(self.velocity[0] - self.speed) < 3.)


def read_frame(sm, now_ns: int) -> LeadFrame | None:
  required = ('carState', 'carControl', 'controlsState', 'radarState', 'modelV2')
  ts = sm.logMonoTime
  if not sm.all_checks(service_list=list(required)) or any(not 0 <= now_ns - ts.get(k, 0) < 100_000_000 for k in required):
    return None
  cs, cc, lead, md = sm['carState'], sm['carControl'], sm['radarState'].leadOne, sm['modelV2']
  if (not cc.longActive or cc.cruiseControl.override or sm['controlsState'].forceDecel or cs.brakePressed or cs.gasPressed or
      cs.standstill or not lead.present or not lead.radar or not lead.modelProb > 0.5 or not md.leadsV3):
    return None
  vision = md.leadsV3[0]
  if (tuple(vision.t) != tuple(ModelConstants.LEAD_T_IDXS) or not vision.x or len(vision.vStd) != len(vision.t) or
      len(md.velocity.x) != len(ModelConstants.T_IDXS)):
    return None
  drop = md.velocity.x[0] - np.interp(4., ModelConstants.T_IDXS, md.velocity.x)
  return LeadFrame(ts['modelV2'], ts['radarState'], lead.radarTrackId, lead.dRel, lead.vLead, lead.aLeadK, cs.vEgo,
                   float(drop), md.action.desiredAcceleration, vision.prob, vision.x[0], tuple(vision.v), tuple(vision.a), vision.vStd[1])
