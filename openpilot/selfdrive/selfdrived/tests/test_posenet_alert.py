from opendbc.car.hyundai.interface import CarInterface
from opendbc.car.hyundai.values import CAR
from opendbc.car.structs import car
from openpilot.cereal import log, messaging
from openpilot.common.realtime import DT_CTRL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.selfdrived.selfdrived import SelfdriveD

EventName = log.OnroadEvent.EventName


class TestPosenetAlert(OpenpilotTestCase):
  def setup_method(self):
    CP = CarInterface.get_non_essential_params(CAR.HYUNDAI_CUSTIN_1ST_GEN)
    CP.openpilotLongitudinalControl = True
    CP.pcmCruise = False
    CP_SP = CarInterface.get_non_essential_params_sp(CP, CAR.HYUNDAI_CUSTIN_1ST_GEN)
    self.selfdrived = SelfdriveD(CP, CP_SP)
    self.selfdrived.initialized = True
    self.selfdrived.sm.seen['deviceMotion'] = True
    self.selfdrived.sm.frame = 1000

  def step(self, hand, mads=True, cruise=False, posenet_ok=False, engage=False):
    motion = messaging.new_message('deviceMotion')
    motion.deviceMotion.posenetOK = posenet_ok
    motion.deviceMotion.inputsOK = True
    self.selfdrived.sm.data['deviceMotion'] = motion.deviceMotion.as_reader()
    self.selfdrived.sm.frame += 1
    self.selfdrived.mads.active = mads
    self.selfdrived.enabled = cruise
    CS = car.CarState.new_message(canValid=True, vEgo=7.0, steeringPressed=hand, buttonEnable=engage)
    self.selfdrived.update_events(CS.as_reader())
    return EventName.posenetInvalid in self.selfdrived.events.names

  def test_no_alert_while_the_driver_steers(self):
    for _ in range(500):
      assert not self.step(hand=True)

  def test_alert_two_seconds_after_the_hand_is_off(self):
    self.step(hand=True)
    alerts = [self.step(hand=False) for _ in range(int(3 / DT_CTRL))]
    first = alerts.index(True)
    assert abs((first + 1) * DT_CTRL - 2.0) < 0.05
    assert all(alerts[first:])
    assert not self.step(hand=True)

  def test_alert_without_a_hand(self):
    assert self.step(hand=False)

  def test_alert_with_cruise_on(self):
    for _ in range(10):
      assert self.step(hand=True, cruise=True)

  def test_still_blocks_engaging(self):
    # steering not on: MADS cannot be engaged on a blind camera
    assert self.step(hand=True, mads=False)
    # cruise button while steering
    assert not self.step(hand=True)
    assert self.step(hand=True, engage=True)
    assert EventName.buttonEnable in self.selfdrived.events.names

  def test_silent_when_the_camera_is_fine(self):
    for hand in (True, False):
      for cruise in (True, False):
        assert not self.step(hand=hand, cruise=cruise, posenet_ok=True)
