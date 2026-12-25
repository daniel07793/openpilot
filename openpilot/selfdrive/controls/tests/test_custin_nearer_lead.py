from openpilot.common.parameterized import parameterized
from opendbc.sunnypilot.car.hyundai.values import HyundaiFlagsSP
from openpilot.selfdrive.controls.radard import NEAR_FRAMES
from openpilot.selfdrive.controls.tests.test_custin_blocking_lead import BEND, LeadTestCase, on_path

V_EGO = 16.
FAR, NEAR, OTHER = 949, 944, 943


class TestCustinNearerLead(LeadTestCase):
  # the recorded approach to a queue in the rain: the camera places it at 68 m, the radar has its last vehicle at 49 m
  POINTS = {FAR: (71., -1.4, 6.6), NEAR: (49., 0., 10.)}

  def follow(self, points=None, camera=68., v=5., y=-.7, frames=NEAR_FRAMES, v_ego=V_EGO, **kwargs):
    lead = self.step(self.POINTS if points is None else points, camera, y, v, v_ego=v_ego, frames=frames, **kwargs)
    self.assertEqual(lead.radarTrackId, FAR)
    return self.radard.radar_state.leadTwo

  def test_nearer_one_is_given_to_the_planner(self):
    self.assertEqual(self.follow(frames=NEAR_FRAMES - 1).radarTrackId, FAR)
    lead = self.follow(frames=1)
    self.assertEqual((lead.present, lead.radar, lead.radarTrackId), (True, True, NEAR))
    self.assertAlmostEqual(lead.dRel, 49., places=4)
    self.assertEqual(lead.modelProb, 0.)

  def test_with_only_the_camera_as_lead(self):
    for _ in range(NEAR_FRAMES):
      lead = self.step({NEAR: (49., 0., 10.)}, 70., -.7, 5., v_ego=V_EGO)
      self.assertFalse(lead.radar)
    self.assertEqual(self.radard.radar_state.leadTwo.radarTrackId, NEAR)

  @parameterized.expand([
    ("next_lane", (49., 3., 10.), {}),
    ("edge_of_the_lane", (49., 1.1, 10.), {}),
    ("as_fast_as_the_car", (49., 0., 15.), {}),
    ("standing", (49., 0., 1.), {}),
    ("oncoming", (49., 0., -10.), {}),
    ("much_faster_than_the_camera_lead", (49., 0., 13.), {}),
    ("much_nearer_than_the_camera_lead", (38., 0., 10.), {}),
    ("camera_lead_does_not_slow_down", (49., 0., 10.), {'v': 15.}),
    ("camera_lead_elsewhere", (49., 0., 10.), {'y': -3.}),
    ("straight_ahead_while_turning", (49., 0., 10.), {'curvature': BEND / 10}),
  ])
  def test_ignores(self, _name, point, camera):
    points = {FAR: (71., camera.get('y', -1.4), camera.get('v', 6.6)), NEAR: point}
    self.assertNotEqual(self.follow(points, frames=3 * NEAR_FRAMES, **camera).radarTrackId, NEAR)

  @parameterized.expand([("on_the_road_ahead", 2), ("in_the_direction_of_the_near_one", 1)])
  def test_in_a_bend(self, _name, power):
    # the camera's lead is on the road at the wrong distance, or in the right direction
    curvature = BEND / 5
    y = on_path(49., curvature) * (68. / 49.) ** power
    points = {FAR: (71., y, 6.6), NEAR: (49., on_path(49., curvature), 10.)}
    self.assertEqual(self.follow(points, y=y, curvature=curvature).radarTrackId, NEAR)

  def test_has_to_prove_itself_again(self):
    self.assertEqual(self.follow().radarTrackId, NEAR)
    self.assertEqual(self.follow({FAR: self.POINTS[FAR]}, frames=1).radarTrackId, FAR)
    self.assertEqual(self.follow(frames=NEAR_FRAMES - 1).radarTrackId, FAR)

  def test_nearest_one(self):
    self.assertEqual(self.follow({**self.POINTS, OTHER: (45., .2, 9.)}).radarTrackId, OTHER)

  def test_first_lead_stays(self):
    self.follow()
    self.assertEqual(self.radard.radar_state.leadOne.radarTrackId, FAR)

  def test_ends_when_the_camera_agrees(self):
    self.follow()
    self.assertEqual(self.step(self.POINTS, 52., 0., 9., v_ego=V_EGO).radarTrackId, NEAR)

  def test_needs_the_steering_angle(self):
    self.sm.valid['controlsState'] = False
    self.assertEqual(self.follow(frames=2 * NEAR_FRAMES).radarTrackId, FAR)

  @parameterized.expand([("no_object_list", 0, "hyundai"), ("other_brand", HyundaiFlagsSP.RADAR_OBJECT_LIST.value, "toyota")])
  def test_other_radars_are_unchanged(self, _name, flags, brand):
    self.radard = self.create(flags, brand)
    self.assertEqual(self.follow(frames=2 * NEAR_FRAMES).radarTrackId, FAR)
