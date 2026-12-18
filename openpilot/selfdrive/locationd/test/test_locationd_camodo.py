import numpy as np

from opendbc.car.hyundai.interface import CarInterface
from opendbc.car.hyundai.values import CAR
from opendbc.car.structs import car
from opendbc.car.vehicle_model import VehicleModel
from openpilot.cereal import log
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.locationd.locationd import (LocationEstimator, HandleLogResult, CAM_ODO_POSE_DELAY, CAM_ODO_RECOVERY_FRAMES,
                                                     CAM_ODO_DISTRUST_MAX_FRAMES, CAM_ODO_DISTRUST_ALERT_FRAMES, VEHICLE_YAWRATE_MAX_AGE,
                                                     VEHICLE_YAWRATE_MIN_SPEED)
from openpilot.selfdrive.locationd.models.pose_kf import States

GearShifter = car.CarState.GearShifter

T0 = 100.0
DT = 0.05  # camera odometry
CAR_SPEED = 15.0
STEER_ANGLE = 90.0  # deg, left


def car_state(v_ego=CAR_SPEED, angle=0.0, gear=GearShifter.drive):
  return car.CarState.new_message(vEgo=v_ego, steeringAngleDeg=angle, gearShifter=gear).as_reader()


def cam_odo(t, speed, yaw_rate=0.0, rot_std=0.01):
  # locationd takes the pose as valid CAM_ODO_POSE_DELAY before the end of frame
  return log.CameraOdometry.new_message(timestampEof=int(round((t + CAM_ODO_POSE_DELAY) * 1e9)), trans=[speed, 0.0, 0.0], transStd=[0.1, 0.1, 0.1],
                                        rot=[0.0, 0.0, float(yaw_rate)], rotStd=[rot_std, rot_std, rot_std]).as_reader()


def gyro(t, yaw_rate):
  # the device z axis is the sensor's negative x axis
  msg = log.SensorEventData.new_message(timestamp=int(round(t * 1e9)), source=log.SensorEventData.SensorSource.lsm6ds3)
  msg.init('gyroUncalibrated').v = [-float(yaw_rate), 0.0, 0.0]
  return msg.as_reader()


class TestLocationdCameraOdometry(OpenpilotTestCase):
  def setup_method(self):
    self.VM = VehicleModel(CarInterface.get_non_essential_params(CAR.HYUNDAI_CUSTIN_1ST_GEN))
    self.est = self.make_estimator()
    self.t = T0

  def make_estimator(self, with_car=True):
    est = LocationEstimator(False)
    est.reset(T0)
    if with_car:
      est.VM = self.VM
    return est

  def frame(self, camodo_speed, v_ego=CAR_SPEED, gear=GearShifter.drive, est=None):
    est = self.est if est is None else est
    self.t += DT
    est.handle_log(self.t, "carState", car_state(v_ego, gear=gear))
    return est.handle_log(self.t, "cameraOdometry", cam_odo(self.t, camodo_speed))

  def posenet_ok(self, est=None):
    est = self.est if est is None else est
    return est.get_msg(True, True, True).deviceMotion.posenetOK

  def test_matching_odometry_is_used(self):
    for _ in range(40):
      assert self.frame(CAR_SPEED) == HandleLogResult.SUCCESS
    assert not self.est.camodo_distrusted
    assert self.posenet_ok()
    np.testing.assert_allclose(self.est.kf.x[States.DEVICE_VELOCITY][0], CAR_SPEED, atol=1.0)

  def test_dropout_kept_out_of_filter(self):
    for _ in range(40):
      self.frame(CAR_SPEED)
    x, filter_time = self.est.kf.x.copy(), self.est.kf.t

    # the model misses the car's motion: next to no speed, and sure of it
    assert self.frame(0.1) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert self.est.camodo_distrusted
    assert self.est.kf.t == filter_time
    np.testing.assert_array_equal(self.est.kf.x, x)

  def test_trusted_again_after_matching_frames(self):
    for _ in range(40):
      self.frame(CAR_SPEED)
    self.frame(0.0)

    for _ in range(CAM_ODO_RECOVERY_FRAMES - 1):
      assert self.frame(CAR_SPEED) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert self.frame(CAR_SPEED) == HandleLogResult.SUCCESS
    assert not self.est.camodo_distrusted
    assert self.est.camodo_distrusted_frames == 0

  def test_recovery_starts_over_on_a_mismatch(self):
    self.frame(0.0)
    for _ in range(CAM_ODO_RECOVERY_FRAMES - 1):
      self.frame(CAR_SPEED)
    # not contradicted, but nowhere near the car's speed either
    assert self.frame(0.3 * CAR_SPEED) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    for _ in range(CAM_ODO_RECOVERY_FRAMES - 1):
      assert self.frame(CAR_SPEED) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert self.frame(CAR_SPEED) == HandleLogResult.SUCCESS

  def test_distrust_times_out(self):
    # odometry that never matches again is not kept out forever
    self.frame(0.0)
    for _ in range(CAM_ODO_DISTRUST_MAX_FRAMES - 1):
      assert self.frame(0.3 * CAR_SPEED) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert not self.posenet_ok()
    assert self.frame(0.3 * CAR_SPEED) == HandleLogResult.SUCCESS
    assert not self.est.camodo_distrusted
    assert self.posenet_ok()

  def test_only_checked_driving_forward(self):
    cases = [
      {"v_ego": VEHICLE_YAWRATE_MIN_SPEED - 0.5},  # creeping
      {"v_ego": 0.0},
      {"gear": GearShifter.reverse},
      {"gear": GearShifter.park},
      {"gear": GearShifter.neutral},
      {"gear": GearShifter.unknown},
    ]
    for kwargs in cases:
      est = self.make_estimator()
      assert self.frame(0.0, est=est, **kwargs) == HandleLogResult.SUCCESS, kwargs
      assert not est.camodo_distrusted, kwargs

    # without a car there is nothing to compare with
    est = self.make_estimator(with_car=False)
    assert self.frame(0.0, est=est) == HandleLogResult.SUCCESS
    assert not est.camodo_distrusted

  def test_short_dropout_is_not_reported(self):
    for _ in range(40):
      self.frame(CAR_SPEED)

    # the time out of the filter counts, and that includes the frames it takes to trust the odometry again
    for i in range(CAM_ODO_DISTRUST_ALERT_FRAMES - CAM_ODO_RECOVERY_FRAMES + 1):
      assert self.frame(0.0) == HandleLogResult.CAMERA_ODO_DISTRUSTED
      assert self.est.camodo_distrusted_frames == i + 1
      assert self.posenet_ok(), f"reported after {i + 1} frames"

    # it is back: nothing was ever reported
    for _ in range(CAM_ODO_RECOVERY_FRAMES - 1):
      assert self.frame(CAR_SPEED) == HandleLogResult.CAMERA_ODO_DISTRUSTED
      assert self.posenet_ok()
    assert self.est.camodo_distrusted_frames == CAM_ODO_DISTRUST_ALERT_FRAMES
    assert self.frame(CAR_SPEED) == HandleLogResult.SUCCESS
    assert not self.est.camodo_distrusted
    assert self.posenet_ok()

  def test_lasting_dropout_is_reported(self):
    for _ in range(40):
      self.frame(CAR_SPEED)
    for _ in range(CAM_ODO_DISTRUST_ALERT_FRAMES):
      self.frame(0.0)
    assert self.posenet_ok()

    self.frame(0.0)
    assert not self.posenet_ok()

    # reported until the odometry is trusted again
    for _ in range(CAM_ODO_RECOVERY_FRAMES - 1):
      self.frame(CAR_SPEED)
      assert not self.posenet_ok()
    self.frame(CAR_SPEED)
    assert self.posenet_ok()

  def test_not_reported_at_low_speed(self):
    v_ego = 4.0  # moving, below the speed posenetOK is reported from
    for _ in range(CAM_ODO_DISTRUST_ALERT_FRAMES + 20):
      assert self.frame(0.0, v_ego=v_ego) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert self.posenet_ok()

    self.est.handle_log(self.t, "carState", car_state(6.0))
    assert not self.posenet_ok()


class TestLocationdVehicleYawRate(OpenpilotTestCase):
  def setup_method(self):
    self.VM = VehicleModel(CarInterface.get_non_essential_params(CAR.HYUNDAI_CUSTIN_1ST_GEN))
    self.est = LocationEstimator(False)
    self.est.reset(T0)
    self.est.VM = self.VM
    # device frame, z points down: negative in a left turn
    self.yaw_rate = -self.VM.yaw_rate(np.radians(STEER_ANGLE), CAR_SPEED, 0.0)

  def test_vehicle_yaw_rate(self):
    assert self.yaw_rate < -0.2

    self.est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE))
    np.testing.assert_allclose(self.est._get_vehicle_yawrate(T0), self.yaw_rate)
    np.testing.assert_allclose(self.est._get_vehicle_yawrate(T0 + VEHICLE_YAWRATE_MAX_AGE - 0.01), self.yaw_rate)
    assert np.isnan(self.est._get_vehicle_yawrate(T0 + VEHICLE_YAWRATE_MAX_AGE + 0.01))  # stale

    self.est.handle_log(T0, "carState", car_state(angle=-STEER_ANGLE))
    np.testing.assert_allclose(self.est._get_vehicle_yawrate(T0), -self.yaw_rate)

  def test_no_vehicle_yaw_rate(self):
    cases = [
      {"v_ego": VEHICLE_YAWRATE_MIN_SPEED - 0.1},
      {"v_ego": -5.0},
      {"gear": GearShifter.reverse},
      {"gear": GearShifter.park},
      {"gear": GearShifter.neutral},
      {"gear": GearShifter.unknown},
    ]
    for kwargs in cases:
      self.est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE))
      assert np.isfinite(self.est._get_vehicle_yawrate(T0))
      self.est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE, **kwargs))
      assert np.isnan(self.est._get_vehicle_yawrate(T0)), kwargs

    self.est.VM = None
    self.est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE))
    assert np.isnan(self.est._get_vehicle_yawrate(T0))

  def test_gyro_overrules_camodo(self):
    self.est.camodo_yawrate_distribution = np.array([0.0, 0.002])  # the odometry sees no turn and is sure of it
    assert self.est._gyro_overrules_camodo(0.3, 0.3)
    assert self.est._gyro_overrules_camodo(0.3, 0.2)
    assert not self.est._gyro_overrules_camodo(0.3, np.nan)  # nothing to arbitrate with
    assert not self.est._gyro_overrules_camodo(0.3, 0.0)  # the car sides with the odometry
    assert not self.est._gyro_overrules_camodo(0.3, 0.1)  # the car sides with neither
    assert not self.est._gyro_overrules_camodo(0.01, 0.3)  # gyro and odometry agree

    self.est.camodo_yawrate_distribution = np.array([0.0, 0.1])  # the odometry is not sure
    assert not self.est._gyro_overrules_camodo(0.3, 0.3)

  def test_gyro_confirmed_by_the_car_is_used(self):
    for with_car in (False, True):
      est = LocationEstimator(False)
      est.reset(T0)
      est.VM = self.VM if with_car else None
      est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE))
      # the odometry sees no turn and is sure of it
      assert est.handle_log(T0, "cameraOdometry", cam_odo(T0, CAR_SPEED, rot_std=2e-4)) == HandleLogResult.SUCCESS
      res = est.handle_log(T0 + 0.01, "gyroscope", gyro(T0 + 0.01, self.yaw_rate))
      assert res == (HandleLogResult.SUCCESS if with_car else HandleLogResult.INPUT_INVALID)

  def test_odometry_contradicted_on_yaw_rate_is_kept_out(self):
    est = self.est
    est.handle_log(T0, "carState", car_state(angle=STEER_ANGLE))
    assert est.handle_log(T0, "cameraOdometry", cam_odo(T0, CAR_SPEED, self.yaw_rate, rot_std=2e-4)) == HandleLogResult.SUCCESS
    for i in range(1, 8):
      t = T0 + 0.01 * i
      assert est.handle_log(t, "gyroscope", gyro(t, self.yaw_rate)) == HandleLogResult.SUCCESS

    # right speed, but no turn where the gyro and the car both see one
    t = T0 + 0.15
    est.handle_log(t, "carState", car_state(angle=STEER_ANGLE))
    assert est.handle_log(t, "cameraOdometry", cam_odo(T0 + 0.04, CAR_SPEED, 0.0, rot_std=2e-4)) == HandleLogResult.CAMERA_ODO_DISTRUSTED
    assert est.camodo_distrusted

    # the gyro is still used
    assert est.handle_log(t, "gyroscope", gyro(t, self.yaw_rate)) == HandleLogResult.SUCCESS
