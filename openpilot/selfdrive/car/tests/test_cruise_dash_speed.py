import numpy as np

from opendbc.car import DT_CTRL
from opendbc.car.structs import car
from openpilot.cereal import custom
from openpilot.common.constants import CV
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.car.cruise import (VCruiseHelper, ClusterSpeedRatio, dash_speed, V_CRUISE_INITIAL, V_CRUISE_UNSET,
                                            CLUSTER_RATIO_MIN_SPEED, CLUSTER_RATIO_LIMITS, CLUSTER_RATIO_RC, IMPERIAL_INCREMENT)

ButtonEvent = car.CarState.ButtonEvent
ButtonType = car.CarState.ButtonEvent.Type

DASH_FACTOR = 1.04  # the dash reads 4% high


class TestClusterSpeedRatio(OpenpilotTestCase):
  def test_dash_speed(self):
    assert dash_speed(car.CarState(vEgo=20.0, vEgoCluster=20.8)) == np.float32(20.8)
    # cars without a dash speed, and any car near standstill
    assert dash_speed(car.CarState(vEgo=20.0)) == 20.0
    assert dash_speed(car.CarState(vEgo=0.3, vEgoCluster=0.0)) == np.float32(0.3)

  def test_starts_at_the_first_reading(self):
    ratio = ClusterSpeedRatio()
    assert ratio.x == 1.0
    np.testing.assert_allclose(ratio.update(20.0, 20.0 * DASH_FACTOR), 1 / DASH_FACTOR)
    np.testing.assert_allclose(ratio.x, 1 / DASH_FACTOR)

  def test_follows_slowly(self):
    ratio = ClusterSpeedRatio()
    ratio.update(20.0, 20.0)
    for _ in range(int(CLUSTER_RATIO_RC / DT_CTRL)):
      ratio.update(20.0, 20.0 * DASH_FACTOR)
    # one time constant in: about 63% of the way
    np.testing.assert_allclose((1.0 - ratio.x) / (1.0 - 1 / DASH_FACTOR), 1 - np.exp(-1), atol=0.02)

    for _ in range(int(10 * CLUSTER_RATIO_RC / DT_CTRL)):
      ratio.update(20.0, 20.0 * DASH_FACTOR)
    np.testing.assert_allclose(ratio.x, 1 / DASH_FACTOR, atol=1e-4)

  def test_not_updated_at_low_speed(self):
    # the dash is in whole units, the ratio means little when slow
    for v_ego, v_ego_cluster in ((CLUSTER_RATIO_MIN_SPEED, 10.0), (10.0, CLUSTER_RATIO_MIN_SPEED), (0.0, 0.0), (10.0, 0.0)):
      ratio = ClusterSpeedRatio()
      assert ratio.update(v_ego, v_ego_cluster) == 1.0

    ratio = ClusterSpeedRatio()
    ratio.update(20.0, 20.0 * DASH_FACTOR)
    x = ratio.x
    for _ in range(1000):
      ratio.update(1.0, 2.0)
    assert ratio.x == x

  def test_limits(self):
    # never above the set speed at the wheels, whatever the dash shows
    ratio = ClusterSpeedRatio()
    assert ratio.update(20.0, 18.0) == CLUSTER_RATIO_LIMITS[1] == 1.0

    ratio = ClusterSpeedRatio()
    assert ratio.update(10.0, 20.0) == CLUSTER_RATIO_LIMITS[0]


class TestVCruiseDashSpeed(OpenpilotTestCase):
  def make_helper(self, pcm_cruise=False):
    return VCruiseHelper(car.CarParams(pcmCruise=pcm_cruise), custom.CarParamsSP(pcmCruiseSpeed=True))

  def drive(self, helper, v_ego, frames=3000, enabled=True, **kwargs):
    for _ in range(frames):
      helper.update_v_cruise(car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR, cruiseState={"available": True}, **kwargs),
                             enabled=enabled, is_metric=True)

  def test_set_at_the_dash_speed(self):
    # set at the speed the driver reads, not at the lower wheel speed
    helper = self.make_helper()
    v_ego = 100.0 * CV.KPH_TO_MS / DASH_FACTOR
    helper.initialize_v_cruise(car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR), V_CRUISE_INITIAL)
    assert helper.v_cruise_kph == 100
    assert helper.v_cruise_cluster_kph == 100

    # no dash speed: the wheel speed
    helper = self.make_helper()
    helper.initialize_v_cruise(car.CarState(vEgo=v_ego), V_CRUISE_INITIAL)
    assert helper.v_cruise_kph == round(100.0 / DASH_FACTOR)

  def test_set_while_overriding_at_the_dash_speed(self):
    helper = self.make_helper()
    helper.initialize_v_cruise(car.CarState(vEgo=10.0, vEgoCluster=10.0 * DASH_FACTOR), V_CRUISE_INITIAL)
    self.drive(helper, 10.0, frames=2)

    v_ego = 100.0 * CV.KPH_TO_MS / DASH_FACTOR
    for pressed in (True, False):
      CS = car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR, gasPressed=True, cruiseState={"available": True})
      CS.buttonEvents = [ButtonEvent(type=ButtonType.decelCruise, pressed=pressed)]
      helper.update_v_cruise(CS, enabled=True, is_metric=True)
    np.testing.assert_allclose(helper.v_cruise_kph, 100.0, atol=0.05)

    # no dash speed: the wheel speed
    helper = self.make_helper()
    helper.initialize_v_cruise(car.CarState(vEgo=10.0), V_CRUISE_INITIAL)
    for pressed in (True, False):
      CS = car.CarState(vEgo=v_ego, gasPressed=True, cruiseState={"available": True})
      CS.buttonEvents = [ButtonEvent(type=ButtonType.decelCruise, pressed=pressed)]
      helper.update_v_cruise(CS, enabled=True, is_metric=True)
    np.testing.assert_allclose(helper.v_cruise_kph, 100.0 / DASH_FACTOR, atol=0.05)

  def test_holds_the_dash_speed(self):
    # the set speed stays what the driver chose, the speed sent to the planner is the wheel speed the dash shows it at
    helper = self.make_helper()
    v_ego = 100.0 * CV.KPH_TO_MS / DASH_FACTOR
    helper.initialize_v_cruise(car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR), V_CRUISE_INITIAL)
    self.drive(helper, v_ego)

    assert helper.v_cruise_kph == 100
    assert helper.v_cruise_cluster_kph == 100
    np.testing.assert_allclose(helper.v_cruise_control_kph, 100.0 / DASH_FACTOR, atol=0.01)
    assert helper.v_cruise_control_kph <= helper.v_cruise_kph

  def test_no_dash_speed(self):
    helper = self.make_helper()
    helper.initialize_v_cruise(car.CarState(vEgo=25.0), V_CRUISE_INITIAL)
    for _ in range(1000):
      helper.update_v_cruise(car.CarState(vEgo=25.0, cruiseState={"available": True}), enabled=True, is_metric=True)
    assert helper.v_cruise_control_kph == helper.v_cruise_kph == 90

  def test_unset(self):
    helper = self.make_helper()
    self.drive(helper, 25.0, frames=500, enabled=False)
    assert helper.cluster_ratio.x < 0.97

    assert helper.v_cruise_kph == V_CRUISE_UNSET
    assert helper.v_cruise_control_kph == V_CRUISE_UNSET

    helper.v_cruise_kph = -1
    assert helper.v_cruise_control_kph == -1
    helper.v_cruise_kph = 0
    assert helper.v_cruise_control_kph == 0

  def test_pcm_cruise_untouched(self):
    # the car's own set speed is already a wheel speed
    helper = self.make_helper(pcm_cruise=True)
    for _ in range(1000):
      CS = car.CarState(vEgo=25.0, vEgoCluster=25.0 * DASH_FACTOR, cruiseState={"available": True, "speed": 27.0, "speedCluster": 28.0})
      helper.update_v_cruise(CS, enabled=True, is_metric=True)
    assert helper.cluster_ratio.x < 0.97
    np.testing.assert_allclose(helper.v_cruise_kph, 27.0 * CV.MS_TO_KPH, rtol=1e-6)
    assert helper.v_cruise_control_kph == helper.v_cruise_kph

  def test_buttons_step_the_set_speed(self):
    # the buttons keep stepping the speed on the dash in whole steps
    helper = self.make_helper()
    v_ego = 100.0 * CV.KPH_TO_MS / DASH_FACTOR
    helper.initialize_v_cruise(car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR), V_CRUISE_INITIAL)
    self.drive(helper, v_ego)

    for pressed in (True, False):
      CS = car.CarState(vEgo=v_ego, vEgoCluster=v_ego * DASH_FACTOR, cruiseState={"available": True})
      CS.buttonEvents = [ButtonEvent(type=ButtonType.accelCruise, pressed=pressed)]
      helper.update_v_cruise(CS, enabled=True, is_metric=False)
    np.testing.assert_allclose(helper.v_cruise_kph, 100 + IMPERIAL_INCREMENT, atol=0.05)
    np.testing.assert_allclose(helper.v_cruise_control_kph, helper.v_cruise_kph / DASH_FACTOR, atol=0.01)
