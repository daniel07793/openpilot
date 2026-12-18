import unittest

from opendbc.testing import parameterized

from opendbc.can import CANPacker
from opendbc.car import Bus, CanData, gen_empty_fingerprint, structs
from opendbc.car.car_helpers import interfaces
from opendbc.car.hyundai.values import CAR, DBC, HyundaiFlags
from opendbc.sunnypilot.car.hyundai.escc import ESCC_MSG
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from opendbc.sunnypilot.car.hyundai.radar_interface_ext import RADAR_TRACKS_210, RADAR_TRACKS_3A5, RADAR_TRACKS_PLATFORMS, radar_lat_sign, radar_track_addrs
from opendbc.sunnypilot.car.hyundai.radar_interface_ext import OBJECT_LIST_ADDRS, OBJECT_LIST_DBC, OBJECT_LIST_MAX_JUMP

ESCC_CARS = [
  (CAR.HYUNDAI_ELANTRA_2021, ESCC_MSG),
]

CAMERA_SCC_CARS = [
  (CAR.HYUNDAI_KONA_EV_2022, 0, 0x420, "SCC11"),
  (CAR.HYUNDAI_IONIQ_5, HyundaiFlags.CANFD_CAMERA_SCC.value, 0x1A0, "SCC_CONTROL"),
]

STANDARD_RADAR_CARS = [
  (CAR.HYUNDAI_ELANTRA_2021, 0),
  (CAR.HYUNDAI_SANTA_FE, 0),
]


class TestRadarInterfaceExt(unittest.TestCase):

  @staticmethod
  def _setup_platform(car_name, additional_flags=0, escc_msg=None):
    """Set up the platform with specific parameters"""
    CarInterface = interfaces[car_name]

    CP = CarInterface.get_non_essential_params(car_name)
    CP.flags |= additional_flags

    CP_SP = CarInterface.get_non_essential_params_sp(CP, car_name)

    CI = CarInterface(CP, CP_SP)

    RD = CI.RadarInterface(CP, CP_SP)

    if escc_msg is not None and hasattr(RD, 'use_escc'):
      try:
        RD.use_escc = True
      except AttributeError:
        object.__setattr__(RD, 'use_escc', True)

    return RD, CP, CP_SP

  @parameterized("car_name, escc_msg", ESCC_CARS)
  def test_escc_radar_interface(self, car_name, escc_msg):
    """Test radar interface for ESCC-enabled cars"""
    RD, CP, CP_SP = self._setup_platform(car_name, escc_msg=escc_msg)

    # Assert that ESCC features are present
    if hasattr(RD, 'use_escc'):
      self.assertTrue(RD.use_escc, "ESCC car should have use_escc=True")
    if hasattr(RD, 'use_radar_interface_ext'):
      self.assertTrue(RD.use_radar_interface_ext, "ESCC car should use radar interface ext")

    # Run radar interface once
    RD.update([])

    # Test radar fault
    if not CP.radarUnavailable and RD.rcp is not None:
      cans = [(0, [CanData(0, b'', 0) for _ in range(5)])]
      rr = RD.update(cans)
      self.assertTrue(rr is None or len(rr.errors) > 0)

  @parameterized("car_name, flags, expected_trigger, msg_src", CAMERA_SCC_CARS)
  def test_camera_scc_radar_interface(self, car_name, flags, expected_trigger, msg_src):
    """Test radar interface for Camera SCC cars"""
    RD, CP, CP_SP = self._setup_platform(car_name, additional_flags=flags)

    # Assert Camera SCC flag is set appropriately
    if flags & HyundaiFlags.CAMERA_SCC:
      self.assertTrue(CP.flags & HyundaiFlags.CAMERA_SCC, "Car should have CAMERA_SCC flag")
    if flags & HyundaiFlags.CANFD_CAMERA_SCC:
      self.assertTrue(CP.flags & HyundaiFlags.CANFD_CAMERA_SCC, "Car should have CANFD_CAMERA_SCC flag")

    # Check if using radar interface ext
    if hasattr(RD, 'use_radar_interface_ext'):
      self.assertTrue(RD.use_radar_interface_ext, "Camera SCC car should use radar interface ext")

    # Verify trigger message
    if hasattr(RD, 'trigger_msg'):
      self.assertEqual(RD.trigger_msg, expected_trigger, f"Expected trigger_msg {expected_trigger}, got {RD.trigger_msg}")

    # Run radar interface once
    RD.update([])

    # Test radar fault
    if not CP.radarUnavailable and RD.rcp is not None:
      cans = [(0, [CanData(0, b'', 0) for _ in range(5)])]
      rr = RD.update(cans)
      self.assertTrue(rr is None or len(rr.errors) > 0)

  @parameterized("car_name, flags", STANDARD_RADAR_CARS)
  def test_standard_radar_interface(self, car_name, flags):
    """Test radar interface for standard radar cars"""
    RD, CP, CP_SP = self._setup_platform(car_name, additional_flags=flags)

    # Standard cars should not use radar interface ext
    if hasattr(RD, 'use_radar_interface_ext'):
      self.assertFalse(RD.use_radar_interface_ext, "Standard car should not use radar interface ext")

    # Run radar interface once
    RD.update([])

    # For standard radar, test the _update method directly if available
    if not CP.radarUnavailable and RD.rcp is not None and \
          hasattr(RD, '_update') and hasattr(RD, 'trigger_msg'):
      # Setup for _update test if needed
      if hasattr(RD, 'updated_messages'):
        RD.updated_messages = {RD.trigger_msg}
      RD._update(RD.updated_messages)

    # Test radar fault
    if not CP.radarUnavailable and RD.rcp is not None:
      cans = [(0, [CanData(0, b'', 0) for _ in range(5)])]
      rr = RD.update(cans)
      self.assertTrue(rr is None or len(rr.errors) > 0)


Ecu = structs.CarParams.Ecu
FW_RIGHT = b'\xf1\x00NX4__               1.00 1.00 99110-N9100         '
FW_LEFT = b'\xf1\x00CV1_ RDR -----      1.00 1.01 99110-CV000         '
MSG_SIZE = {RADAR_TRACKS_210: 32, RADAR_TRACKS_3A5: 24}


def _radar_fw(version):
  return [structs.CarParams.CarFw(ecu=Ecu.fwdRadar, fwVersion=version, address=0x7d0, request=[b'\x22\xf1\x00'])]


def _fingerprint(tracks=None, bus2=None):
  # LFA steering harness: A-CAN is bus 1
  fingerprint = gen_empty_fingerprint()
  if tracks is not None:
    fingerprint[1].update({addr: MSG_SIZE[tracks] for addr in radar_track_addrs(tracks)})
  fingerprint[2].update(bus2 or {})
  return fingerprint


class TestRadarTracks(unittest.TestCase):
  @staticmethod
  def _setup(car_name, fingerprint, car_fw):
    CarInterface = interfaces[car_name]
    CP = CarInterface.get_params(car_name, fingerprint, car_fw, False, False, False)
    CP.carFw = car_fw
    CP_SP = CarInterface.get_params_sp(CP, car_name, fingerprint, car_fw, False, False, False)
    return CarInterface.RadarInterface(CP, CP_SP)

  def test_lat_sign(self):
    for version, sign in ((FW_RIGHT, -1.0), (FW_LEFT, 1.0), (b'\xf1\x00JK1_ SCC FHCUP      1.00 1.02 99110-AR200         ', 0.0)):
      self.assertEqual(radar_lat_sign(_radar_fw(version)), sign)

  @parameterized("car_name", [c for c in CAR if c.config.flags & HyundaiFlags.CANFD])
  def test_detection_all_canfd(self, car_name):
    # every verified camera SCC platform picks its family from the fingerprint
    for tracks in (RADAR_TRACKS_210, RADAR_TRACKS_3A5):
      RD = self._setup(car_name, _fingerprint(tracks), _radar_fw(FW_LEFT))
      expected = tracks if RD.CP.flags & HyundaiFlags.CANFD_CAMERA_SCC and car_name in RADAR_TRACKS_PLATFORMS else None
      self.assertEqual(RD.tracks, expected)
      self.assertEqual(bool(RD.CP_SP.flags & HyundaiFlagsSP.RADAR_TRACKS), expected is not None)

  def test_detection(self):
    partial = _fingerprint()
    partial[1][RADAR_TRACKS_210.start_addr] = 32
    wrong_size = _fingerprint()
    wrong_size[1].update({addr: 8 for addr in radar_track_addrs(RADAR_TRACKS_210)})
    cases = [
      # ccNC without HDA II switches radar SCC to camera SCC before detection
      (CAR.KIA_CARNIVAL_4TH_GEN, _fingerprint(RADAR_TRACKS_3A5, {0x161: 32, 0x162: 32}), FW_LEFT, RADAR_TRACKS_3A5),
      (CAR.KIA_CARNIVAL_4TH_GEN, _fingerprint(RADAR_TRACKS_3A5), FW_LEFT, None),
      (CAR.HYUNDAI_TUCSON_4TH_GEN, _fingerprint(), FW_RIGHT, None),
      (CAR.HYUNDAI_TUCSON_4TH_GEN, partial, FW_RIGHT, None),
      (CAR.HYUNDAI_TUCSON_4TH_GEN, wrong_size, FW_RIGHT, None),
      (CAR.HYUNDAI_TUCSON_4TH_GEN, _fingerprint(RADAR_TRACKS_210), None, None),
      (CAR.GENESIS_GV70_1ST_GEN, _fingerprint(RADAR_TRACKS_3A5), b'\xf1\x00JK1_ SCC FHCUP      1.00 1.02 99110-AR200         ', None),
      # not route-verified: US4_ RDR, 210 family
      (CAR.HYUNDAI_STARIA_4TH_GEN, _fingerprint(RADAR_TRACKS_210), FW_LEFT, None),
      # HDA II: LKA steering
      (CAR.KIA_EV6, _fingerprint(RADAR_TRACKS_210, {0x50: 16}), FW_LEFT, None),
    ]
    for car_name, fingerprint, fw, tracks in cases:
      with self.subTest(car_name=car_name, tracks=tracks):
        RD = self._setup(car_name, fingerprint, _radar_fw(fw) if fw else [])
        self.assertEqual(RD.tracks, tracks)
        self.assertEqual(bool(RD.CP_SP.flags & HyundaiFlagsSP.RADAR_TRACKS), tracks is not None)

  @parameterized("car_name, tracks, fw, y_rel", [(CAR.HYUNDAI_TUCSON_4TH_GEN, RADAR_TRACKS_210, FW_RIGHT, 1.5),
                                                  (CAR.HYUNDAI_SONATA_2024, RADAR_TRACKS_3A5, FW_LEFT, -1.5)])
  def test_tracks(self, car_name, tracks, fw, y_rel):
    RD = self._setup(car_name, _fingerprint(tracks), _radar_fw(fw))
    packer = CANPacker(tracks.dbc)
    slot = tracks.slots[-1]
    measured, coasted = tracks.valid_states

    def cycle(t, state):
      msgs = []
      for addr in radar_track_addrs(tracks):
        values = {f'{slot}{tracks.state}': state, f'{slot}LONG_DIST': 30.0, f'{slot}LAT_DIST': -1.5,
                  f'{slot}REL_SPEED': -2.0} if addr == tracks.start_addr + 4 else {}
        msgs.append(packer.make_can_msg(f"RADAR_TRACK_{addr:x}", 1, values))
      return RD.update([(int(t * 1e9), msgs)])

    pts = [cycle(i * 0.05, measured).points for i in range(3)]
    self.assertTrue(all(len(p) == 1 for p in pts))
    pt = pts[-1][0]
    self.assertEqual((round(pt.dRel, 2), round(pt.yRel, 2), round(pt.vRel, 2)), (30.0, y_rel, -2.0))
    self.assertEqual({p[0].trackId for p in pts}, {pt.trackId})
    self.assertEqual(len(cycle(0.15, coasted).points), 1)
    self.assertEqual(len(cycle(0.2, 0).points), 0)
    self.assertNotEqual(cycle(0.25, measured).points[0].trackId, pt.trackId)


def _object_list_fingerprint(size=8):
  fingerprint = gen_empty_fingerprint()
  fingerprint[1].update(dict.fromkeys(OBJECT_LIST_ADDRS, size))
  return fingerprint


class TestObjectList(unittest.TestCase):
  # radar SCC on classic CAN: ten objects on bus 1, each with its own id and its speed over ground
  CAR_NAME = CAR.HYUNDAI_CUSTIN_1ST_GEN
  FW = b'\xf1\x00KU__ SCC F-CUP      1.00 1.02 99110-O3000         '

  @staticmethod
  def _setup(fingerprint, alpha_long=False, car_name=CAR_NAME, car_fw=None):
    CarInterface = interfaces[car_name]
    CP = CarInterface.get_params(car_name, fingerprint, car_fw or [], alpha_long, False, False)
    CP.carFw = car_fw or []
    CP_SP = CarInterface.get_params_sp(CP, car_name, fingerprint, car_fw or [], alpha_long, False, False)
    return CarInterface.RadarInterface(CP, CP_SP), CP

  def test_detection(self):
    # the side LAT_DIST is positive on is fixed, so the radar FW makes no difference
    for alpha_long in (False, True):
      for car_fw in ([], _radar_fw(self.FW)):
        RD, CP = self._setup(_object_list_fingerprint(), alpha_long, car_fw=car_fw)
        self.assertFalse(CP.radarUnavailable)
        self.assertTrue(RD.object_list)
        self.assertIsNone(RD.tracks)
        self.assertFalse(RD.CP_SP.flags & HyundaiFlagsSP.RADAR_TRACKS)
        self.assertEqual(RD.trigger_msg, 0x253)

  def test_no_detection(self):
    for fingerprint in (gen_empty_fingerprint(), _object_list_fingerprint(size=4)):
      RD, _ = self._setup(fingerprint)
      self.assertFalse(RD.object_list)

    # the list is only read on the car it was decoded on
    RD, _ = self._setup(_object_list_fingerprint(), car_name=CAR.HYUNDAI_SANTA_FE)
    self.assertFalse(RD.object_list)

  def test_real_frame(self):
    # HYUNDAI_CUSTIN_1ST_GEN 2025: a car ahead in the lane to the right, at 47 km/h over ground
    RD, _ = self._setup(_object_list_fingerprint())
    RD.rcp.update([(0, [(0x238, bytes.fromhex("1e92817b8d3e1248"), 1)])])
    msg = RD.rcp.vl["RADAR_TRACK_238"]
    self.assertAlmostEqual(msg['LONG_DIST'], 48.9, places=2)
    self.assertAlmostEqual(msg['LAT_DIST'], 1.15, places=2)
    self.assertAlmostEqual(msg['ABS_SPEED'], 12.95, places=2)
    self.assertEqual(msg['TRACK_ID'], 36)

  def test_objects(self):
    RD, _ = self._setup(_object_list_fingerprint())
    radar_packer = CANPacker(OBJECT_LIST_DBC)
    pt_packer = CANPacker(DBC[self.CAR_NAME][Bus.pt])
    t = 0.0

    def cycle(objects, kph=72.0):
      # objects: slot -> (TRACK_ID, LONG_DIST), all 1.5 m to the right at 18 m/s over ground
      nonlocal t
      t += 0.03
      msgs = []
      if kph is not None:
        msgs.append(pt_packer.make_can_msg("WHL_SPD11", 0, {f"WHL_SPD_{w}": kph for w in ("FL", "FR", "RL", "RR")}))
      for slot, addr in enumerate(OBJECT_LIST_ADDRS):
        values = {}
        if slot in objects:
          values = {"TRACK_ID": objects[slot][0], "LONG_DIST": objects[slot][1], "LAT_DIST": 1.5, "ABS_SPEED": 18.0}
        msgs.append(radar_packer.make_can_msg(f"RADAR_TRACK_{addr:x}", 1, values))
      return RD.update([(int(t * 1e9), msgs)])

    track_ids = set()
    for i in range(5):
      rr = cycle({3: (36, 30.0 - 0.05 * i)})
      self.assertFalse(rr.errors.canError)
      self.assertEqual(len(rr.points), 1)
      pt = rr.points[0]
      self.assertAlmostEqual(pt.dRel, 30.0 - 0.05 * i, places=2)
      self.assertAlmostEqual(pt.yRel, -1.5, places=2)
      self.assertAlmostEqual(pt.vRel, -2.0, places=2)
      track_ids.add(pt.trackId)
    self.assertEqual(len(track_ids), 1)

    # the radar re-sorts its list: the same object in another slot is the same track
    rr = cycle({0: (12, 80.0), 4: (36, 29.75)})
    self.assertEqual(len(rr.points), 2)
    self.assertTrue(next(p.trackId for p in rr.points if p.dRel < 50) in track_ids)

    # vRel follows the ego speed
    rr = cycle({4: (36, 29.7)}, kph=36.0)
    self.assertEqual(len(rr.points), 1)
    self.assertAlmostEqual(rr.points[0].vRel, 8.0, places=2)
    self.assertTrue(rr.points[0].trackId in track_ids)

    # an id the radar hands to another object is a new track
    rr = cycle({4: (36, 29.7 + OBJECT_LIST_MAX_JUMP + 1)})
    self.assertNotIn(rr.points[0].trackId, track_ids)
    track_ids.add(rr.points[0].trackId)

    self.assertEqual(len(cycle({}).points), 0)
    self.assertNotIn(cycle({4: (36, 29.7)}).points[0].trackId, track_ids)

  def test_no_ego_speed(self):
    # without wheel speeds there is no vRel to give
    RD, _ = self._setup(_object_list_fingerprint())
    packer = CANPacker(OBJECT_LIST_DBC)
    for i in range(5):
      msgs = [packer.make_can_msg(f"RADAR_TRACK_{addr:x}", 1, {"TRACK_ID": 36, "LONG_DIST": 30.0} if addr == 0x238 else {}) for addr in OBJECT_LIST_ADDRS]
      rr = RD.update([(int((i + 1) * 0.03e9), msgs)])
      self.assertTrue(rr.errors.canError)
      self.assertEqual(len(rr.points), 0)
