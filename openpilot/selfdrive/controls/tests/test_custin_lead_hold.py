from types import SimpleNamespace

from opendbc.car import structs
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.cereal import log
from openpilot.common.parameterized import parameterized
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA, RadarD

V_EGO = 10.
SCOOTER, CAR = 261, 267


class Messages(dict):
  def __init__(self):
    super().__init__(carState=SimpleNamespace(vEgo=V_EGO))
    self.seen = {'modelV2': True}
    self.recv_frame = {'carState': 0}
    self.logMonoTime = {'modelV2': 0}

  def all_checks(self):
    return True


class TestCustinLeadHold(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    self.sm = Messages()
    self.radard = self.create()

  def create(self, flags=HyundaiFlagsSP.RADAR_OBJECT_LIST.value, brand="hyundai"):
    return RadarD(structs.CarParams(brand=brand), structs.CarParamsSP(flags=flags))

  def lead(self, points, distance, y=0., v=0., prob=.99, v_ego=V_EGO):
    """points: id -> (distance, y, speed). The remaining arguments describe the camera's lead. Positive y is left."""
    model = log.ModelDataV2()
    for lead in model.init('leadsV3', 2):
      lead.prob = prob
      lead.x, lead.y, lead.v, lead.a = [distance + RADAR_TO_CAMERA], [-y], [v], [0.]
      lead.xStd, lead.yStd, lead.vStd = [1.], [.3], [.5]
    self.sm['modelV2'] = model
    self.sm['carState'].vEgo = v_ego
    self.sm.recv_frame['carState'] += 1
    self.radard.v_ego_hist.extend([v_ego] * self.radard.v_ego_hist.maxlen)
    tracks = [SimpleNamespace(trackId=i, dRel=d, yRel=py, vRel=pv - v_ego) for i, (d, py, pv) in points.items()]
    self.radard.update(self.sm, SimpleNamespace(points=tracks, errors=structs.RadarData.Error()))
    # both leads follow the same rule
    one, two = self.radard.radar_state.leadOne, self.radard.radar_state.leadTwo
    self.assertEqual((one.present, one.dRel), (two.present, two.dRel))
    return one

  def confirm_scooter(self):
    self.assertEqual(self.lead({SCOOTER: (20., 0., 0.)}, 20.).radarTrackId, SCOOTER)

  def test_does_not_jump_to_the_car_behind_a_scooter(self):
    self.confirm_scooter()
    for scooter, camera in ((18.2, 24.2), (12.6, 18.2), (9.4, 14.7), (5.3, 9.9)):
      lead = self.lead({SCOOTER: (scooter, -.1, 0.), CAR: (scooter + 7., -.7, 0.)}, camera)
      self.assertEqual(lead.radarTrackId, SCOOTER)
      self.assertAlmostEqual(lead.dRel, scooter, places=4)

  def test_keeps_radar_when_the_camera_is_far_off(self):
    # in a bend, so that the camera's lead is also further to the side
    self.assertTrue(self.lead({CAR: (78., 5.2, 19.)}, 91., 7.2, 19., v_ego=25.).radar)
    for distance, y, camera, camera_y in ((67., 3.2, 92., 6.1), (62., 1.2, 94., 3.7), (57., .6, 83., 1.3)):
      lead = self.lead({CAR: (distance, y, 18.6)}, camera, camera_y, 19., v_ego=25.)
      self.assertTrue(lead.radar)
      self.assertAlmostEqual(lead.dRel, distance, places=4)

  def test_hold_survives_a_moment_of_disagreement(self):
    self.confirm_scooter()
    self.assertFalse(self.lead({SCOOTER: (12., 0., 0.)}, 25.).radar)
    self.assertEqual(self.lead({SCOOTER: (12., 0., 0.)}, 18.).radarTrackId, SCOOTER)

  @parameterized.expand([
    ("moved_aside", (13., 1.2, 0.)),
    ("different_speed", (13., 0., 4.)),
    ("much_nearer", (10., 0., 0.)),
  ])
  def test_releases_what_the_camera_does_not_see(self, _name, point):
    self.confirm_scooter()
    self.assertEqual(self.lead({SCOOTER: point, CAR: (22., 0., 0.)}, 20.).radarTrackId, CAR)

  def test_unconfirmed_object_is_not_held(self):
    self.assertEqual(self.lead({SCOOTER: (13., 0., 0.), CAR: (20., 0., 0.)}, 20.).radarTrackId, CAR)

  def test_nearer_match_wins(self):
    self.confirm_scooter()
    self.assertEqual(self.lead({SCOOTER: (20., 0., 0.), CAR: (14., 0., 0.)}, 14.).radarTrackId, CAR)

  def test_slower_lead_further_ahead_wins(self):
    near, slow = (74., 0., 25.4), (91., 0., 23.)
    self.assertEqual(self.lead({SCOOTER: (76., 0., 25.4)}, 76., v=25.4, v_ego=30.).radarTrackId, SCOOTER)
    self.assertEqual(self.lead({SCOOTER: near, CAR: slow}, 91., v=24., v_ego=30.).radarTrackId, CAR)
    # the same place at the same speed is no reason to give up the nearer one
    self.radard = self.create()
    self.lead({SCOOTER: (76., 0., 25.4)}, 76., v=25.4, v_ego=30.)
    self.assertEqual(self.lead({SCOOTER: near, CAR: (91., 0., 25.4)}, 91., v=25.4, v_ego=30.).radarTrackId, SCOOTER)

  def test_forgets_without_a_lead_or_track(self):
    points = {SCOOTER: (13., 0., 0.), CAR: (20., 0., 0.)}
    self.confirm_scooter()
    for _ in range(20):
      lead = self.lead(points, 20., prob=0.)
    self.assertFalse(lead.present)
    self.assertEqual(self.lead(points, 20.).radarTrackId, CAR)

    self.radard = self.create()
    self.confirm_scooter()
    self.lead({CAR: (20., 0., 0.)}, 20.)
    self.assertEqual(self.lead(points, 20.).radarTrackId, CAR)

  @parameterized.expand([("no_object_list", 0, "hyundai"), ("other_brand", HyundaiFlagsSP.RADAR_OBJECT_LIST.value, "toyota")])
  def test_other_radars_are_unchanged(self, _name, flags, brand):
    self.radard = self.create(flags, brand)
    self.confirm_scooter()
    self.assertEqual(self.lead({SCOOTER: (12.6, 0., 0.), CAR: (19.5, 0., 0.)}, 18.2).radarTrackId, CAR)
