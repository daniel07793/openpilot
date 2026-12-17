from typing import NamedTuple

from opendbc.can.dbc import SignalType
from opendbc.can.parser import CANParser
from opendbc.car import structs, Bus
from opendbc.car.common.conversions import Conversions as CV
from opendbc.car.hyundai.hyundaicanfd import CanBus
from opendbc.car.hyundai.values import CAR, DBC, HyundaiFlags

from opendbc.sunnypilot.car.hyundai.escc import EsccRadarInterfaceBase
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP

Ecu = structs.CarParams.Ecu


class RadarTrackLayout(NamedTuple):
  dbc: str
  addrs: range
  size: int
  slots: tuple[str, ...]
  state: str
  valid_states: tuple[int, ...]
  lat_sign: float | None = None  # None: read it from the radar FW
  object_list: bool = False  # objects carry their own id and their speed over ground


# 3 = measured, 4 = coasted
LAYOUT_3A5 = RadarTrackLayout("hyundai_radar_3a5_3c4_generated", range(0x3A5, 0x3A5 + 32), 24, ("",), "STATE", (3, 4))
# 2 = measured, 3 = coasted
LAYOUT_210 = RadarTrackLayout("hyundai_radar_210_21f_generated", range(0x210, 0x210 + 16), 32, ("1_", "2_"), "STATE_ALT", (2, 3))

# MRR-20 on classic CAN: ten objects of three frames each, the first frame has all we read. LAT_DIST is positive right
LAYOUT_238 = RadarTrackLayout("hyundai_radar_238_255_generated", range(0x238, 0x238 + 30, 3), 8, ("",), "", (), lat_sign=-1.0, object_list=True)

# a reused TRACK_ID shows up as a jump in distance no object makes in one 30 ms cycle
OBJECT_LIST_MAX_JUMP = 5.0

# camera SCC platforms whose tracks were checked against the camera's own lead
RADAR_TRACK_LAYOUTS: dict[str, RadarTrackLayout] = {
  CAR.HYUNDAI_TUCSON_4TH_GEN: LAYOUT_210,
  CAR.HYUNDAI_SANTA_CRUZ_1ST_GEN: LAYOUT_210,
  CAR.KIA_SPORTAGE_5TH_GEN: LAYOUT_210,
  CAR.KIA_EV6: LAYOUT_210,
  CAR.GENESIS_GV60_EV_1ST_GEN: LAYOUT_210,
  CAR.HYUNDAI_IONIQ_5: LAYOUT_210,
  CAR.KIA_CARNIVAL_4TH_GEN: LAYOUT_3A5,
  CAR.KIA_K4_2025: LAYOUT_3A5,
  CAR.HYUNDAI_KONA_2ND_GEN: LAYOUT_3A5,
  CAR.HYUNDAI_SONATA_2024: LAYOUT_3A5,
  CAR.HYUNDAI_IONIQ_6: LAYOUT_3A5,
  CAR.KIA_K5_2025: LAYOUT_3A5,
  CAR.KIA_NIRO_EV_2ND_GEN: LAYOUT_3A5,
  CAR.KIA_NIRO_HEV_2ND_GEN: LAYOUT_3A5,
  CAR.KIA_SORENTO_2024: LAYOUT_3A5,
  # radar SCC on classic CAN, checked against SCC11's lead and, with openpilot longitudinal, the vision lead
  CAR.HYUNDAI_CUSTIN_1ST_GEN: LAYOUT_238,
}


def radar_lat_sign(car_fw) -> float | None:
  # LAT_DIST direction is per radar: "NX4__ ..." radars are positive right, "CV1_ RDR ..." radars positive left
  for fw in car_fw:
    if fw.ecu != Ecu.fwdRadar or not fw.fwVersion.startswith(b"\xf1\x00"):
      continue
    tokens = fw.fwVersion[2:].split()
    if len(tokens) > 1 and tokens[1] == b"RDR":
      return 1.0
    if tokens and tokens[0].endswith(b"__"):
      return -1.0
  return None


def _decode_only(cp: CANParser, signals: tuple[str, ...]) -> CANParser:
  # ~0.7 ms device per radar update without this; the wide CAN FD frames carry signals we never read
  for state in cp.message_states.values():
    state.signals = [s for s in state.signals if s.name in signals or s.type != SignalType.DEFAULT]
  return cp


class RadarInterfaceExt(EsccRadarInterfaceBase):
  msg_src: str
  trigger_msg: int
  rcp: CANParser | None
  pts: dict[int, structs.RadarData.RadarPoint]

  def __init__(self, CP: structs.CarParams, CP_SP: structs.CarParamsSP):
    EsccRadarInterfaceBase.__init__(self, CP, CP_SP)
    self.CP = CP
    self.CP_SP = CP_SP

    self.track_id = 0
    layout = RADAR_TRACK_LAYOUTS.get(CP.carFingerprint) if CP_SP.flags & HyundaiFlagsSP.RADAR_TRACKS else None
    lat_sign = layout.lat_sign if layout is not None and layout.lat_sign is not None else radar_lat_sign(CP.carFw)
    self.tracks = (layout, lat_sign) if layout is not None and lat_sign is not None else None
    self.ego_cp: CANParser | None = None

  @property
  def use_radar_tracks(self) -> bool:
    return self.tracks is not None

  @property
  def use_radar_interface_ext(self) -> bool:
    return self.use_escc or self.use_radar_tracks or self.CP.flags & (HyundaiFlags.CAMERA_SCC | HyundaiFlags.CANFD_CAMERA_SCC)

  def get_msg_src(self) -> str:
    if self.use_escc:
      return "ESCC"
    return "SCC_CONTROL" if self.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC else "SCC11"

  def get_radar_ext_can_parser(self) -> CANParser | None:
    if self.tracks is not None:
      layout = self.tracks[0]
      messages = [(f"RADAR_TRACK_{addr:x}", 20) for addr in layout.addrs]
      cp = CANParser(layout.dbc, messages, CanBus(self.CP).ACAN)
      if layout.object_list:
        # speed over ground only becomes vRel with the ego speed, which the radar does not send
        self.ego_cp = CANParser(DBC[self.CP.carFingerprint][Bus.pt], [("WHL_SPD11", 50)], 0)
        return _decode_only(cp, ("LONG_DIST", "LAT_DIST", "ABS_SPEED", "TRACK_ID"))
      return _decode_only(cp, tuple(slot + sig for slot in layout.slots for sig in (layout.state, "LONG_DIST", "LAT_DIST", "REL_SPEED")))

    if self.ESCC.enabled:
      lead_src, bus = "ESCC", 0
    elif self.CP.flags & (HyundaiFlags.CAMERA_SCC | HyundaiFlags.CANFD_CAMERA_SCC):
      lead_src = "SCC_CONTROL" if self.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC else "SCC11"
      bus = CanBus(self.CP).CAM if self.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC else 2
    else:
      return None

    messages = [(lead_src, 50)]
    return CANParser(DBC[self.CP.carFingerprint][Bus.pt], messages, bus)

  def get_trigger_msg(self, default_trigger_msg) -> int:
    if self.tracks is not None:
      return self.tracks[0].addrs[-1]
    if self.ESCC.enabled:
      return self.ESCC.trigger_msg
    if self.CP.flags & (HyundaiFlags.CAMERA_SCC | HyundaiFlags.CANFD_CAMERA_SCC):
      return 0x1A0 if self.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC else 0x420
    return default_trigger_msg

  def initialize_radar_ext(self, default_trigger_msg) -> None:
    if self.ESCC.enabled:
      self.use_escc = True

    self.rcp = self.get_radar_ext_can_parser()
    self.trigger_msg = self.get_trigger_msg(default_trigger_msg)

  def update_ego_speed(self, can_strings) -> None:
    if self.ego_cp is not None:
      self.ego_cp.update(can_strings)

  def update_ext(self, rcp: CANParser, ret: structs.RadarData) -> structs.RadarData:
    if not rcp.can_valid or (self.ego_cp is not None and not self.ego_cp.can_valid):
      ret.errors.canError = True
      return ret

    if self.tracks is not None:
      if self.tracks[0].object_list:
        return self.update_object_list(rcp, ret, *self.tracks)
      return self.update_radar_tracks(rcp, ret, *self.tracks)

    for ii in range(1):
      msg_src = self.get_msg_src()
      msg = rcp.vl[msg_src]

      if ii not in self.pts:
        self.pts[ii] = structs.RadarData.RadarPoint()
        self.pts[ii].trackId = self.track_id
        self.track_id += 1

      valid = msg['ACC_ObjDist'] < 204.6 if self.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC else msg['ACC_ObjStatus']
      if valid:
        self.pts[ii].dRel = msg['ACC_ObjDist']
        self.pts[ii].yRel = float('nan')  # FIXME-SP: Only some cars have lateral position from SCC
        self.pts[ii].vRel = msg['ACC_ObjRelSpd']

      else:
        del self.pts[ii]

    ret.points = list(self.pts.values())
    return ret

  def update_radar_tracks(self, rcp: CANParser, ret: structs.RadarData, layout: RadarTrackLayout, lat_sign: float) -> structs.RadarData:
    for addr in layout.addrs:
      msg = rcp.vl[f"RADAR_TRACK_{addr:x}"]

      for i, slot in enumerate(layout.slots):
        key = addr * len(layout.slots) + i

        if msg[f"{slot}{layout.state}"] not in layout.valid_states:
          self.pts.pop(key, None)
          continue

        if key not in self.pts:
          self.pts[key] = structs.RadarData.RadarPoint()
          self.pts[key].trackId = self.track_id
          self.track_id += 1

        self.pts[key].dRel = msg[f"{slot}LONG_DIST"]
        self.pts[key].yRel = lat_sign * msg[f"{slot}LAT_DIST"]
        self.pts[key].vRel = msg[f"{slot}REL_SPEED"]

    ret.points = list(self.pts.values())
    return ret

  def update_object_list(self, rcp: CANParser, ret: structs.RadarData, layout: RadarTrackLayout, lat_sign: float) -> structs.RadarData:
    assert self.ego_cp is not None
    whl = self.ego_cp.vl["WHL_SPD11"]
    v_ego = (whl["WHL_SPD_FL"] + whl["WHL_SPD_FR"] + whl["WHL_SPD_RL"] + whl["WHL_SPD_RR"]) / 4 * CV.KPH_TO_MS * self.CP.wheelSpeedFactor

    # an object can change slots between cycles, so points are keyed by the radar's own id rather than by address
    seen = set()
    for addr in layout.addrs:
      msg = rcp.vl[f"RADAR_TRACK_{addr:x}"]

      # an empty slot is all zeros
      if msg["LONG_DIST"] <= 0:
        continue

      key = int(msg["TRACK_ID"])
      seen.add(key)

      if key not in self.pts or abs(msg["LONG_DIST"] - self.pts[key].dRel) > OBJECT_LIST_MAX_JUMP:
        self.pts[key] = structs.RadarData.RadarPoint()
        self.pts[key].trackId = self.track_id
        self.track_id += 1

      self.pts[key].dRel = msg["LONG_DIST"]
      self.pts[key].yRel = lat_sign * msg["LAT_DIST"]
      self.pts[key].vRel = msg["ABS_SPEED"] - v_ego

    for key in self.pts.keys() - seen:
      del self.pts[key]

    ret.points = list(self.pts.values())
    return ret
