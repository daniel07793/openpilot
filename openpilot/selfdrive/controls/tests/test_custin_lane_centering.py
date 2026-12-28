from types import SimpleNamespace

import numpy as np

from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import custin_lane_centering as lc
from openpilot.selfdrive.controls.lib.custin_lane_centering import LaneCentering
from openpilot.selfdrive.controls.radard import RADAR_TO_CAMERA
from openpilot.selfdrive.modeld.constants import ModelConstants

X = np.array(ModelConstants.X_IDXS)
V = 22.0
BEND = 1 / 400


def frame(offset=0.0, curvature=BEND, width=3.3, prob=0.99, ahead=0.0, coming=None):
  """The car sits offset m to the right of the middle; the lane is ahead m wider from 30 m on; coming: curvature from 1 s ahead on"""
  t = np.array(ModelConstants.T_IDXS)
  yaw = curvature * V * t if coming is None else V * (curvature * np.minimum(t, 1.0) + coming * np.maximum(t - 1.0, 0.0))
  middle = -offset + curvature * X ** 2 / 2
  extra = np.where(X > 30, ahead, 0.0)
  lines = [SimpleNamespace(x=X, y=middle + side) for side in (-1.5 * width, -width / 2 - extra, width / 2, 1.5 * width)]
  return SimpleNamespace(orientation=SimpleNamespace(t=t, z=yaw), action=SimpleNamespace(desiredCurvature=curvature), laneLines=lines, laneLineProbs=[prob] * 4)


def run(centering, seconds, allowed=True, v=V, blocked=(False, False), tracks=(), **kw):
  model = frame(**kw)
  return [centering.update(allowed, v, model, *blocked, tracks) * v ** 2 for _ in range(round(seconds / DT_MDL))]


def vehicle(distance, side, closing=0.0, curvature=BEND, offset=0.4, lateral=3.3):
  """A radar point in the lane next to ours, side 1 is right"""
  x = distance + RADAR_TO_CAMERA
  return SimpleNamespace(dRel=distance, yRel=-(-offset + curvature * x ** 2 / 2 + side * lateral), vRel=-closing)


class TestLaneCentering(OpenpilotTestCase):
  def setup_method(self):
    self.c = LaneCentering()

  def test_steers_out_of_the_bend(self):
    for side in (-1, 1):
      self.c.reset()
      accel = run(self.c, 8, offset=side * 0.4, curvature=side * BEND)
      assert accel[-1] * side < -0.1
      assert max(np.abs(accel)) <= lc.MAX_ACCEL + 1e-9

  def test_never_into_the_bend(self):
    for side in (-1, 1):
      for offset in (0.4, 0.0, -0.2, -0.6):
        self.c.reset()
        assert max(np.array(run(self.c, 8, offset=side * offset, curvature=side * BEND)) * side) <= 0.0

  def test_nothing_on_straights(self):
    for offset in (-0.5, 0.5):
      assert not np.any(run(self.c, 4, offset=offset, curvature=1 / 5000))

  def test_grows_with_the_bend(self):
    for side, radii in ((-1, (4000, 2000, 1000)), (1, (900, 600, 400))):
      accel = []
      for radius in radii:
        self.c.reset()
        accel.append(-side * run(self.c, 10, offset=side * 0.1, curvature=side / radius)[-1])
      assert 0 < accel[0] < accel[1] < accel[2]

  def test_nothing_in_gentle_bends_to_the_right(self):
    assert not np.any(run(self.c, 10, offset=0.1, curvature=1 / 1500))

  def test_steady_near_the_middle(self):
    """No letting go and pulling again while the car moves a little around its line"""
    run(self.c, 12, offset=0.12)
    accel = [self.c.update(True, V, frame(offset=0.08 + 0.07 * np.sin(i / 20))) * V ** 2 for i in range(400)]
    assert np.ptp(accel) < 0.005
    assert abs(accel[-1]) > 0.05

  def test_starts_before_the_bend(self):
    assert run(self.c, 2, offset=0.1, curvature=0.0, coming=BEND)[-1] < -0.01

  def test_smooth(self):
    accel = run(self.c, 3, offset=0.6) + run(self.c, 2, offset=0.6, allowed=False) + run(self.c, 3, offset=-0.6, curvature=-BEND)
    assert np.max(np.abs(np.diff([0.0] + accel))) <= lc.RATE_RELEASE * DT_MDL + 1e-9
    self.c.reset()
    assert np.max(np.abs(np.diff(run(self.c, 6, offset=0.6) + run(self.c, 6, offset=0.6, curvature=0.0)))) <= lc.RATE * DT_MDL + 1e-9

  def test_lets_go(self):
    changes = ({'allowed': False}, {'blocked': (True, False)}, {'v': 7.0})
    for kw in changes:
      self.c.reset()
      assert run(self.c, 8, offset=0.4)[-1] < -0.1
      assert abs(run(self.c, 0.5, **{'offset': 0.4, **kw})[-1]) < 1e-9, kw

  def test_lets_go_without_clear_lines(self):
    for kw in ({'prob': 0.5}, {'width': 2.4}, {'width': 4.5}):
      self.c.reset()
      before = run(self.c, 8, offset=0.4)[-1]
      assert abs(run(self.c, 0.8, offset=0.4, **kw)[-1] - before) < 0.01, kw  # steady through a short gap
      assert abs(run(self.c, 5, offset=0.4, **kw)[-1]) < 1e-9, kw  # then fades out

  def test_lets_go_past_the_middle(self):
    assert run(self.c, 8, offset=0.4)[-1] < -0.1
    assert not np.any(run(self.c, 6, offset=-lc.PAST - 0.05)[10:])

  def test_car_beside_after_a_change_of_bends(self):
    """In a bend to the left the request goes to the right; a car on the right ends it although the next bend goes to the right"""
    assert run(self.c, 10, offset=-0.4, curvature=-BEND)[-1] > 0.1
    assert run(self.c, 1.5, offset=0.0, curvature=BEND)[-1] > 0.05
    assert run(self.c, 0.4, offset=0.0, curvature=BEND, blocked=(False, True))[-1] <= 0.0

  def test_car_on_the_inside_does_not_matter(self):
    assert run(self.c, 8, offset=0.4, blocked=(False, True))[-1] < -0.1

  def test_lets_go_before_the_lane_widens(self):
    assert run(self.c, 8, offset=0.4)[-1] < -0.1
    run(self.c, 0.5, offset=0.4, ahead=0.4)
    assert not np.any(run(self.c, lc.WIDENING_HOLD - 0.2, offset=0.4)[20:])
    assert run(self.c, 4, offset=0.4)[-1] < -0.1

  def test_one_noisy_frame_is_not_a_wider_lane(self):
    run(self.c, 8, offset=0.4)
    run(self.c, 0.05, offset=0.4, ahead=0.8)
    assert run(self.c, 1, offset=0.4)[-1] < -0.1

  def test_vehicle_about_to_be_passed(self):
    """In this bend to the right the request goes to the left"""
    for track in (vehicle(5, -1), vehicle(7.5, -1, closing=-2), vehicle(20, -1, closing=6), vehicle(38, -1, closing=10)):
      self.c.reset()
      assert run(self.c, 8, offset=0.4)[-1] < -0.1
      accel = run(self.c, 2.5, offset=0.4, tracks=[track])
      assert abs(accel[-1]) < 1e-9, track
      assert np.max(np.abs(np.diff(accel))) <= lc.RATE_TRAFFIC * DT_MDL + 1e-9

  def test_vehicle_that_does_not_matter(self):
    oncoming = vehicle(20, -1, closing=2 * V)
    standing = vehicle(20, -1, closing=V)
    for track in (vehicle(12, -1), vehicle(25, -1, closing=2), vehicle(38, -1, closing=-3), vehicle(5, 1), vehicle(5, -1, lateral=0.5),
                  vehicle(5, -1, lateral=7.0), oncoming, standing):
      self.c.reset()
      other = LaneCentering()
      assert run(self.c, 8, offset=0.4, tracks=[track]) == run(other, 8, offset=0.4), track

  def test_one_radar_blip_does_not_matter(self):
    run(self.c, 8, offset=0.4)
    run(self.c, 0.1, offset=0.4, tracks=[vehicle(5, -1)])
    assert run(self.c, 1, offset=0.4)[-1] < -0.1

  def test_vehicle_between_radar_and_blind_spot(self):
    """Out of sight of the front radar and not yet seen by the sensors at the rear: still held, then the correction comes back slowly"""
    run(self.c, 8, offset=0.4)
    run(self.c, 2, offset=0.4, tracks=[vehicle(3, -1)])
    assert not np.any(run(self.c, lc.TRAFFIC_HOLD - 0.1, offset=0.4))
    accel = run(self.c, 6, offset=0.4)
    assert accel[-1] < -0.1
    assert np.max(np.abs(np.diff(accel))) <= lc.RATE * DT_MDL + 1e-9

  def test_blind_spot_is_faster_than_the_radar(self):
    run(self.c, 8, offset=0.4)
    assert abs(run(self.c, 0.5, offset=0.4, tracks=[vehicle(5, -1)], blocked=(True, False))[-1]) < 1e-9

  def test_no_model_output(self):
    model = frame(offset=0.4)
    model.laneLines = []
    model.orientation = SimpleNamespace(t=[], z=[])
    assert self.c.update(True, V, model) == 0.0
