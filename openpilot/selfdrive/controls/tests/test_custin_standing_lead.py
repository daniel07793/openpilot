from types import SimpleNamespace

from opendbc.car import structs
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.cereal import log
from openpilot.common.parameterized import parameterized
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.radard import PATH_FRAMES, RADAR_TO_CAMERA, RadarD

V_EGO = 10.
TRUCK, OTHER = 206, 209
BEND = .012  # 1/m, to the right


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


class TestCustinStandingLead(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    self.sm = Messages()
    self.radard = self.create()

  def create(self, flags=HyundaiFlagsSP.RADAR_OBJECT_LIST.value, brand="hyundai"):
    return RadarD(structs.CarParams(brand=brand), structs.CarParamsSP(flags=flags))

  def step(self, points, camera=40., prob=.2, v_ego=V_EGO, curvature=BEND, frames=1):
    """points: id -> (distance, y, speed). camera and prob describe the camera's lead. Positive y is left."""
    model = log.ModelDataV2()
    for lead in model.init('leadsV3', 2):
      lead.prob = prob
      lead.x, lead.y, lead.v, lead.a = [camera + RADAR_TO_CAMERA], [0.], [0.], [0.]
      lead.xStd, lead.yStd, lead.vStd = [5.], [1.], [2.]
    self.sm.update(modelV2=model, carState=SimpleNamespace(vEgo=v_ego), controlsState=SimpleNamespace(curvature=curvature))
    self.radard.v_ego_hist.extend([v_ego] * self.radard.v_ego_hist.maxlen)
    tracks = [SimpleNamespace(trackId=i, dRel=d, yRel=y, vRel=v - v_ego) for i, (d, y, v) in points.items()]
    for _ in range(frames):
      self.sm.recv_frame['carState'] += 1
      self.radard.update(self.sm, SimpleNamespace(points=tracks, errors=structs.RadarData.Error()))
    self.assertFalse(prob < .5 and self.radard.radar_state.leadTwo.present)
    return self.radard.radar_state.leadOne

  def follow(self):
    lead = self.step({TRUCK: (40., on_path(40.), 0.)}, frames=PATH_FRAMES)
    self.assertEqual((lead.present, lead.radarTrackId), (True, TRUCK))

  def test_follows_a_standing_car_in_a_bend(self):
    truck = {TRUCK: (40., on_path(40.), -.8)}
    self.assertFalse(self.step(truck, frames=PATH_FRAMES - 1).present)
    lead = self.step(truck)
    self.assertTrue(lead.present and lead.radar)
    self.assertEqual(lead.radarTrackId, TRUCK)
    self.assertAlmostEqual(lead.dRel, 40., places=4)
    self.assertAlmostEqual(lead.modelProb, .2, places=4)  # still the camera's doubt

  @parameterized.expand([
    ("beside_the_path", (40., on_path(40.) + 1.5, 0.), {}),
    ("straight_ahead_while_turning", (40., 0., 0.), {}),
    ("moving", (40., on_path(40.), 3.), {}),
    ("oncoming", (40., on_path(40.), -8.), {}),
    ("not_seen_by_the_camera", (40., on_path(40.), 0.), {'prob': .05}),
    ("camera_means_something_else", (40., on_path(40.), 0.), {'camera': 65.}),
    ("no_need_to_brake_yet", (60., on_path(60.), 0.), {'camera': 60.}),
    ("too_far", (75., on_path(75.), 0.), {'camera': 75., 'v_ego': 25.}),
  ])
  def test_ignores(self, _name, point, camera):
    self.assertFalse(self.step({TRUCK: point}, frames=2 * PATH_FRAMES, **camera).present)

  def test_kept_until_it_leaves_the_path(self):
    self.follow()
    # braking has begun, so that less than the entry threshold is needed
    self.assertTrue(self.step({TRUCK: (35., on_path(35.) + 1.5, 0.)}, 35., v_ego=6.).present)
    self.assertFalse(self.step({TRUCK: (34., on_path(34.) + 2., 0.)}, 34., v_ego=6.).present)
    # back on the path, it has to prove itself again
    self.assertFalse(self.step({TRUCK: (33., on_path(33.), 0.)}, 33.).present)

  def test_gone_from_the_radar(self):
    self.follow()
    self.assertFalse(self.step({}).present)

  def test_nearest_one(self):
    points = {OTHER: (44., on_path(44.), 0.), TRUCK: (38., on_path(38.), 0.)}
    self.assertEqual(self.step(points, frames=PATH_FRAMES).radarTrackId, TRUCK)

  def test_camera_takes_over(self):
    self.follow()
    # as soon as the camera is sure, its own choice counts
    lead = self.step({TRUCK: (40., on_path(40.), 0.), OTHER: (20., 0., 0.)}, 20., .9)
    self.assertEqual(lead.radarTrackId, OTHER)

  @parameterized.expand(["seen", "alive", "valid"])
  def test_needs_the_steering_angle(self, check):
    getattr(self.sm, check)['controlsState'] = False
    self.assertFalse(self.step({TRUCK: (40., on_path(40.), 0.)}, frames=2 * PATH_FRAMES).present)

  @parameterized.expand([("nan", float('nan')), ("inf", float('inf'))])
  def test_unusable_curvature(self, _name, curvature):
    self.assertFalse(self.step({TRUCK: (40., 0., 0.)}, curvature=curvature, frames=2 * PATH_FRAMES).present)

  @parameterized.expand([("no_object_list", 0, "hyundai"), ("other_brand", HyundaiFlagsSP.RADAR_OBJECT_LIST.value, "toyota")])
  def test_other_radars_are_unchanged(self, _name, flags, brand):
    self.radard = self.create(flags, brand)
    self.assertFalse(self.step({TRUCK: (40., on_path(40.), 0.)}, frames=2 * PATH_FRAMES).present)
