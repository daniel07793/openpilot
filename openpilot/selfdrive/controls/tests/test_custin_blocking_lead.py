from types import SimpleNamespace

from opendbc.car import structs
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.cereal import log
from openpilot.common.parameterized import parameterized
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.radard import NEXT_FRAMES, RADAR_TO_CAMERA, RadarD

V_EGO = 6.
SCOOTER, CAR, MOVING = 536, 546, 490
BEND = .02  # 1/m, to the right


def on_path(distance, curvature=BEND):
  return -curvature * (distance + RADAR_TO_CAMERA) ** 2 / 2.


class Messages(dict):
  def __init__(self):
    super().__init__()
    self.seen = {'modelV2': True, 'controlsState': True}
    self.alive = {'controlsState': True}
    self.valid = {'controlsState': True}
    self.recv_frame = {'carState': 0}
    self.logMonoTime = {'modelV2': 0}

  def all_checks(self):
    return True


class LeadTestCase(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    self.sm = Messages()
    self.radard = self.create()

  def create(self, flags=HyundaiFlagsSP.RADAR_OBJECT_LIST.value, brand="hyundai"):
    return RadarD(structs.CarParams(brand=brand), structs.CarParamsSP(flags=flags))

  def step(self, points, camera, y=0., v=0., prob=.99, v_ego=V_EGO, curvature=0., frames=1, second=None):
    """points: id -> (distance, y, speed). camera, y, v and prob describe the camera's lead, second its other one. Positive y is left."""
    model = log.ModelDataV2()
    for lead, distance in zip(model.init('leadsV3', 2), (camera, camera if second is None else second), strict=True):
      lead.prob = prob
      lead.x, lead.y, lead.v, lead.a = [distance + RADAR_TO_CAMERA], [-y], [v], [0.]
      lead.xStd, lead.yStd, lead.vStd = [1.], [.3], [.5]
    self.sm.update(modelV2=model, carState=SimpleNamespace(vEgo=v_ego), controlsState=SimpleNamespace(curvature=curvature))
    self.radard.v_ego_hist.extend([v_ego] * self.radard.v_ego_hist.maxlen)
    tracks = [SimpleNamespace(trackId=i, dRel=d, yRel=py, vRel=pv - v_ego) for i, (d, py, pv) in points.items()]
    for _ in range(frames):
      self.sm.recv_frame['carState'] += 1
      self.radard.update(self.sm, SimpleNamespace(points=tracks, errors=structs.RadarData.Error()))
    return self.radard.radar_state.leadOne


class TestCustinBlockingLead(LeadTestCase):
  def follow_scooter(self):
    self.assertEqual(self.step({SCOOTER: (12., .8, 0.)}, 12., .5).radarTrackId, SCOOTER)

  def test_keeps_a_scooter_at_the_edge(self):
    # the recorded stop: the camera goes on to the car behind a scooter that still stands in the way
    self.follow_scooter()
    for distance, y, speed in ((8.6, .9, -.6), (6.6, 1., -.8), (4.1, 1.1, -.8), (1.3, 1.2, -.5)):
      points = {SCOOTER: (distance, y, speed), CAR: (distance + 2.6, 0., 0.)}
      lead = self.step(points, distance + 2.5, -.2, .2)
      self.assertEqual(lead.radarTrackId, SCOOTER)
      self.assertAlmostEqual(lead.dRel, distance, places=4)
      self.assertAlmostEqual(lead.modelProb, .99, places=4)
      # the planner still gets the camera's choice as the second lead
      self.assertEqual(self.radard.radar_state.leadTwo.radarTrackId, CAR)

  def test_kept_when_the_camera_sees_nothing(self):
    self.follow_scooter()
    lead = self.step({SCOOTER: (6., 1.1, 0.)}, 50., prob=0., frames=40)
    self.assertEqual((lead.present, lead.radarTrackId), (True, SCOOTER))

  def test_does_not_drive_off_with_the_car_beyond(self):
    self.follow_scooter()
    lead = self.step({SCOOTER: (3., 1.1, 0.), CAR: (12., 0., 5.)}, 12., v=5., v_ego=0.)
    self.assertEqual(lead.radarTrackId, SCOOTER)
    self.assertEqual(lead.modelProb, 0.)  # otherwise the planner moves it on like the camera's lead

  @parameterized.expand([
    ("out_of_the_way", (6., 1.45, 0.)),
    ("out_of_the_way_right", (6., -1.45, 0.)),
    ("drives_off", (6., 1.1, 3.)),
    ("too_far", (16., 1.1, 0.)),
  ])
  def test_released(self, _name, point):
    self.follow_scooter()
    self.assertEqual(self.step({SCOOTER: point, CAR: (18., 0., 0.)}, 18.).radarTrackId, CAR)

  def test_released_when_steering_around_it(self):
    self.follow_scooter()
    points = {SCOOTER: (6., 1.1, 0.), CAR: (10., 0., 0.)}
    self.assertEqual(self.step(points, 10.).radarTrackId, SCOOTER)
    self.assertEqual(self.step(points, 10., curvature=BEND).radarTrackId, CAR)

  def test_in_a_bend(self):
    self.step({SCOOTER: (12., on_path(12.) + .8, 0.)}, 12., on_path(12.) + .8, curvature=BEND)
    points = {SCOOTER: (9., on_path(9.) - 1.2, 0.), CAR: (13., on_path(13.), 0.)}
    self.assertEqual(self.step(points, 13., on_path(13.), curvature=BEND).radarTrackId, SCOOTER)

  def test_never_followed(self):
    points = {SCOOTER: (6., 1.1, 0.), CAR: (10., 0., 0.)}
    self.assertEqual(self.step(points, 10., frames=10).radarTrackId, CAR)

  def test_gone_from_the_radar(self):
    self.follow_scooter()
    self.step({CAR: (10., 0., 0.)}, 10.)
    self.assertEqual(self.step({SCOOTER: (6., 1.1, 0.), CAR: (10., 0., 0.)}, 10.).radarTrackId, CAR)

  def test_nearer_lead_wins(self):
    self.follow_scooter()
    points = {SCOOTER: (9., 1.1, 0.), CAR: (5., 0., 0.)}
    self.assertEqual(self.step(points, 5.).radarTrackId, CAR)
    # and the scooter is not forgotten meanwhile
    self.assertEqual(self.step({SCOOTER: (9., 1.1, 0.), CAR: (12., 0., 0.)}, 12.).radarTrackId, SCOOTER)

  @parameterized.expand(["seen", "alive", "valid"])
  def test_needs_the_steering_angle(self, check):
    self.follow_scooter()
    getattr(self.sm, check)['controlsState'] = False
    self.assertEqual(self.step({SCOOTER: (6., 1.2, 0.), CAR: (10., 0., 0.)}, 10.).radarTrackId, CAR)

  @parameterized.expand([("no_object_list", 0, "hyundai"), ("other_brand", HyundaiFlagsSP.RADAR_OBJECT_LIST.value, "toyota")])
  def test_other_radars_are_unchanged(self, _name, flags, brand):
    self.radard = self.create(flags, brand)
    self.follow_scooter()
    self.assertEqual(self.step({SCOOTER: (6., 1.1, 0.), CAR: (10., 0., 0.)}, 10.).radarTrackId, CAR)


class TestCustinNextLead(LeadTestCase):
  POINTS = {MOVING: (24., -.8, 4.8), SCOOTER: (28.8, .1, .8)}

  def follow(self, points=None, v=3., frames=NEXT_FRAMES, **kwargs):
    lead = self.step(points or self.POINTS, 24.5, -.7, v, frames=frames, **kwargs)
    self.assertEqual(lead.radarTrackId, MOVING)
    return self.radard.radar_state.leadTwo

  def test_standing_one_is_given_to_the_planner(self):
    self.assertEqual(self.follow(frames=NEXT_FRAMES - 1).radarTrackId, MOVING)
    lead = self.follow(frames=1)
    self.assertEqual((lead.present, lead.radar, lead.radarTrackId), (True, True, SCOOTER))
    self.assertAlmostEqual(lead.dRel, 28.8, places=4)
    self.assertEqual(lead.modelProb, 0.)

  @parameterized.expand([
    ("camera_does_not_slow_down", (28.8, .1, 0.), {'v': 4.3}),
    ("beside_the_path", (28.8, 1.4, 0.), {}),
    ("moving", (28.8, .1, 2.5), {}),
    ("oncoming", (28.8, .1, -5.), {}),
    ("far_from_what_the_camera_means", (33., .1, 0.), {}),
    ("straight_ahead_while_turning", (28.8, .1, 0.), {'curvature': BEND}),
  ])
  def test_ignores(self, _name, point, camera):
    self.assertEqual(self.follow({MOVING: (24., -.8, 4.8), SCOOTER: point}, frames=2 * NEXT_FRAMES, **camera).radarTrackId, MOVING)

  def test_has_to_prove_itself_again(self):
    self.assertEqual(self.follow().radarTrackId, SCOOTER)
    self.assertEqual(self.follow(v=4.8, frames=1).radarTrackId, MOVING)
    self.assertEqual(self.follow(frames=NEXT_FRAMES - 1).radarTrackId, MOVING)

  def test_nearest_one(self):
    self.assertEqual(self.follow({**self.POINTS, CAR: (27., 0., 0.)}).radarTrackId, CAR)

  def test_other_second_lead_that_needs_more_room_stays(self):
    points = {**self.POINTS, CAR: (18., 0., 2.5)}
    self.assertEqual(self.follow(points, second=18.).radarTrackId, CAR)

  def test_ends_with_the_camera_on_the_standing_one(self):
    self.follow()
    self.assertEqual(self.step(self.POINTS, 27.5, 0., .8).radarTrackId, SCOOTER)

  @parameterized.expand([("no_object_list", 0, "hyundai"), ("other_brand", HyundaiFlagsSP.RADAR_OBJECT_LIST.value, "toyota")])
  def test_other_radars_are_unchanged(self, _name, flags, brand):
    self.radard = self.create(flags, brand)
    self.assertEqual(self.follow(frames=2 * NEXT_FRAMES).radarTrackId, MOVING)
