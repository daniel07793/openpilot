import numpy as np

from opendbc.car.structs import car
from openpilot.cereal import log
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.accel_boost import (AccelBoost, get_accel_boost, CLEAR_ACCEL_BP, CLEAR_ACCEL_V, CLEAR_JERK,
                                                          CLEAR_MODEL_ACCEL_GATE, CLEAR_PLAN_GATE, CLEAR_SPEED_GATE)

Personality = log.LongitudinalPersonality

V_EGO = 20.0
PLAN_T = [float(t) for t in range(11)]
SETTLE_FRAMES = int(10 / DT_MDL)


def make_sm(v_ego=V_EGO, plan_ahead=0.0, personality=Personality.standard, should_stop=False):
  # plan_ahead: m/s the plan's average speed over the next 10 s runs ahead of the current speed
  model = log.ModelDataV2.new_message()
  model.position.t = PLAN_T
  model.position.x = [(v_ego + plan_ahead) * t for t in PLAN_T]
  model.action.shouldStop = should_stop
  return {
    'selfdriveState': log.SelfdriveState.new_message(personality=personality),
    'modelV2': model,
    'carState': car.CarState.new_message(vEgo=v_ego),
  }


def clear_accel(v_ego=V_EGO, personality=Personality.standard):
  return get_accel_boost(personality)[2] * float(np.interp(v_ego, CLEAR_ACCEL_BP, CLEAR_ACCEL_V))


def settle(boost, a_model=0.0, curve_offset=0.0, frames=SETTLE_FRAMES, **kwargs):
  sm = make_sm(**kwargs)
  out = a_model
  for _ in range(frames):
    out = boost.update(sm, a_model, curve_offset)
  return out


class TestAccelBoostClearRoad(OpenpilotTestCase):
  def test_personalities(self):
    relaxed, standard, aggressive = (get_accel_boost(p) for p in (Personality.relaxed, Personality.standard, Personality.aggressive))
    assert relaxed == (0.0, 0.0, 0.0)
    assert all(0.0 < s < a for s, a in zip(standard, aggressive, strict=True))
    assert aggressive[2] == 1.0
    with self.assertRaises(NotImplementedError):
      get_accel_boost(99)

  def test_allowance_is_modest(self):
    # an allowance to get back to the set speed with, tapering off with speed
    assert CLEAR_ACCEL_BP == sorted(CLEAR_ACCEL_BP)
    assert CLEAR_ACCEL_V == sorted(CLEAR_ACCEL_V, reverse=True)
    assert 0.0 < min(CLEAR_ACCEL_V) and max(CLEAR_ACCEL_V) <= 1.0
    assert CLEAR_MODEL_ACCEL_GATE[1] <= 0.0  # full only when the model does not want to slow at all

  def test_relaxed_follows_the_model(self):
    boost = AccelBoost()
    for a_model in (-1.0, -0.05, 0.0, 0.3, 1.0):
      assert settle(boost, a_model, personality=Personality.relaxed) == a_model
      assert boost.clear_allowance == 0.0

  def test_clear_road_raises_the_target(self):
    # the model holds the speed and asks for no gas: the target may be raised so the set speed can lead
    for personality in (Personality.standard, Personality.aggressive):
      for v_ego in (8.0, 20.0, 33.0):
        boost = AccelBoost()
        out = settle(boost, 0.0, v_ego=v_ego, personality=personality)
        np.testing.assert_allclose(out, clear_accel(v_ego, personality), atol=1e-6)
        assert boost.clear_allowance > 0.0
    assert clear_accel(20.0, Personality.standard) < clear_accel(20.0, Personality.aggressive)

  def test_builds_up_slowly(self):
    boost = AccelBoost()
    sm = make_sm()
    prev, steps = 0.0, 0
    while boost.clear_allowance < 0.9 * clear_accel() and steps < 1000:
      boost.update(sm, 0.0, 0.0)
      assert boost.clear_allowance - prev <= CLEAR_JERK * DT_MDL + 1e-9
      prev = boost.clear_allowance
      steps += 1
    assert steps >= 0.9 * clear_accel() / (CLEAR_JERK * DT_MDL) - 1

  def test_never_lowers_the_model(self):
    for a_model in (0.6, 1.0, 2.0):
      boost = AccelBoost()
      assert settle(boost, a_model) >= a_model
      assert boost.clear_allowance == 0.0

  def test_model_slowing_takes_over_at_once(self):
    boost = AccelBoost()
    settle(boost, 0.0)
    assert boost.clear_allowance > 0.3

    out = boost.update(make_sm(), CLEAR_MODEL_ACCEL_GATE[0], 0.0)
    assert boost.clear_allowance == 0.0
    assert out <= CLEAR_MODEL_ACCEL_GATE[0] + get_accel_boost(Personality.standard)[0]

    for a_model in (-0.5, -2.0):
      out = boost.update(make_sm(), a_model, 0.0)
      assert boost.clear_allowance == 0.0
      assert out <= a_model + get_accel_boost(Personality.standard)[0]

  def test_fades_as_the_model_asks_to_slow(self):
    full = AccelBoost()
    settle(full, 0.0)
    half = AccelBoost()
    settle(half, float(np.mean(CLEAR_MODEL_ACCEL_GATE)))
    assert 0.3 * full.clear_allowance < half.clear_allowance < 0.7 * full.clear_allowance

  def test_off_in_curves(self):
    boost = AccelBoost()
    settle(boost, 0.0)
    assert boost.clear_allowance > 0.3

    out = boost.update(make_sm(), -0.3, -0.3)  # the curve speed offset is already in the model's target
    assert boost.clear_allowance == 0.0
    assert out == -0.3

  def test_off_when_stopping(self):
    boost = AccelBoost()
    settle(boost, 0.0)
    boost.update(make_sm(should_stop=True), 0.0, 0.0)
    assert boost.clear_allowance == 0.0
    settle(boost, 0.0, should_stop=True)
    assert boost.clear_allowance == 0.0

  def test_off_when_the_plan_slows(self):
    boost = AccelBoost()
    assert settle(boost, 0.0, plan_ahead=CLEAR_PLAN_GATE[0]) == 0.0
    assert boost.clear_allowance == 0.0

    # a slowdown showing up in the plan takes it away within the plan filter's time
    boost = AccelBoost()
    settle(boost, 0.0)
    settle(boost, 0.0, plan_ahead=-2.0, frames=int(2.0 / DT_MDL))
    assert boost.clear_allowance == 0.0

  def test_starting_off_is_left_to_the_model(self):
    boost = AccelBoost()
    out = settle(boost, 0.0, v_ego=CLEAR_SPEED_GATE[0])
    assert boost.clear_allowance == 0.0
    assert out == boost.bias_filter.x  # the model's own target, with only the bias that was there before

    boost = AccelBoost()
    settle(boost, 0.0, v_ego=0.0)
    assert boost.clear_allowance == 0.0

    half = AccelBoost()
    settle(half, 0.0, v_ego=float(np.mean(CLEAR_SPEED_GATE)))
    assert 0.0 < half.clear_allowance < clear_accel(float(np.mean(CLEAR_SPEED_GATE)))

  def test_reset(self):
    boost = AccelBoost()
    settle(boost, 0.0)
    assert boost.clear_allowance > 0.0
    boost.reset()
    assert boost.clear_allowance == 0.0
    assert boost.bias_filter.x == 0.0
    # and it builds up from nothing again
    boost.update(make_sm(), 0.0, 0.0)
    assert 0.0 < boost.clear_allowance <= CLEAR_JERK * DT_MDL + 1e-9
