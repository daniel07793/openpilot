from opendbc.car.hyundai.interface import CarInterface
from opendbc.car.hyundai.values import CAR
from opendbc.car.structs import car
from openpilot.cereal import log, custom, messaging
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.selfdrived.selfdrived import SelfdriveD

EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName
LaneChangeState = log.LaneChangeState
LaneChangeDirection = log.LaneChangeDirection

ROAD_EDGE = EventNameSP.laneChangeRoadEdge


class TestLaneChangeEvents(OpenpilotTestCase):
  def setup_method(self):
    CP = CarInterface.get_non_essential_params(CAR.HYUNDAI_CUSTIN_1ST_GEN)
    CP_SP = CarInterface.get_non_essential_params_sp(CP, CAR.HYUNDAI_CUSTIN_1ST_GEN)
    self.selfdrived = SelfdriveD(CP, CP_SP)
    self.selfdrived.initialized = True

  def step(self, state, direction=LaneChangeDirection.left, edge=True, **car_state):
    model = messaging.new_message('modelV2')
    model.modelV2.meta.laneChangeState = state
    model.modelV2.meta.laneChangeDirection = direction
    self.selfdrived.sm.data['modelV2'] = model.modelV2.as_reader()

    model_sp = messaging.new_message('modelDataV2SP')
    model_sp.modelDataV2SP.leftLaneChangeEdgeBlock = edge and direction == LaneChangeDirection.left
    model_sp.modelDataV2SP.rightLaneChangeEdgeBlock = edge and direction == LaneChangeDirection.right
    self.selfdrived.sm.data['modelDataV2SP'] = model_sp.modelDataV2SP.as_reader()

    self.selfdrived.update_events(car.CarState.new_message(vEgo=20.0, **car_state).as_reader())
    return self.selfdrived.events.names, self.selfdrived.events_sp.names

  def change_lanes(self, direction=LaneChangeDirection.left):
    for state in (LaneChangeState.preLaneChange, LaneChangeState.laneChangeStarting, LaneChangeState.laneChangeFinishing):
      events, events_sp = self.step(state, direction, edge=False)
      assert ROAD_EDGE not in events_sp
    assert EventName.laneChange in events

  def test_road_edge_on_a_new_lane_change(self):
    for direction in (LaneChangeDirection.left, LaneChangeDirection.right):
      self.step(LaneChangeState.off, direction)
      for _ in range(50):
        events, events_sp = self.step(LaneChangeState.preLaneChange, direction)
        assert ROAD_EDGE in events_sp
        assert EventName.preLaneChangeLeft not in events and EventName.preLaneChangeRight not in events

  def test_no_road_edge_after_a_finished_lane_change(self):
    # blinker left on in the new lane, with the road edge next to it
    for direction in (LaneChangeDirection.left, LaneChangeDirection.right):
      self.step(LaneChangeState.off, direction)
      self.change_lanes(direction)
      for _ in range(200):
        events, events_sp = self.step(LaneChangeState.preLaneChange, direction)
        assert ROAD_EDGE not in events_sp
        assert EventName.preLaneChangeLeft not in events and EventName.preLaneChangeRight not in events

  def test_no_road_edge_after_a_lane_change_that_only_started(self):
    self.step(LaneChangeState.off)
    self.step(LaneChangeState.preLaneChange, edge=False)
    self.step(LaneChangeState.laneChangeStarting, edge=False)
    _, events_sp = self.step(LaneChangeState.preLaneChange)
    assert ROAD_EDGE not in events_sp

  def test_road_edge_again_with_a_new_blinker(self):
    self.step(LaneChangeState.off)
    self.change_lanes()
    _, events_sp = self.step(LaneChangeState.preLaneChange)
    assert ROAD_EDGE not in events_sp

    # blinker off, and on again
    self.step(LaneChangeState.off)
    _, events_sp = self.step(LaneChangeState.preLaneChange)
    assert ROAD_EDGE in events_sp

  def test_other_prompts_stay_after_a_finished_lane_change(self):
    self.step(LaneChangeState.off)
    self.change_lanes()

    # a free lane next to the new one: the usual prompt
    events, events_sp = self.step(LaneChangeState.preLaneChange, edge=False)
    assert EventName.preLaneChangeLeft in events
    assert ROAD_EDGE not in events_sp

    # a car in the blind spot still gets its warning
    events, events_sp = self.step(LaneChangeState.preLaneChange, leftBlindspot=True)
    assert EventName.laneChangeBlocked in events
    assert ROAD_EDGE not in events_sp

  def test_blind_spot_before_road_edge(self):
    self.step(LaneChangeState.off)
    events, events_sp = self.step(LaneChangeState.preLaneChange, leftBlindspot=True)
    assert EventName.laneChangeBlocked in events
    assert ROAD_EDGE not in events_sp
