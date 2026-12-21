import os
from types import SimpleNamespace
from unittest.mock import patch

from opendbc.car.hyundai.values import CAR
from openpilot.common.params import ParamKeyFlag, Params, UnknownKeyName
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib import custin_braking
from openpilot.selfdrive.ui.sunnypilot import custin
from openpilot.sunnypilot.system.params_migration import run_migration


class TestCustinSettings(OpenpilotTestCase):
  def setUp(self):
    self.cp = SimpleNamespace(carFingerprint=CAR.HYUNDAI_CUSTIN_1ST_GEN, openpilotLongitudinalControl=True, radarUnavailable=False)
    self.state = SimpleNamespace(CP=self.cp, params=Params(), engaged=False, is_offroad=lambda: True, has_longitudinal_control=True)
    self.enterContext(patch.object(custin, "ui_state", self.state))
    self.enterContext(patch.object(custin_braking, "PC", False))

  def read_settings(self):
    braking = custin_braking.CustinBraking(self.cp)
    return braking.v50, braking.profile

  def test_device_settings_persist_and_latch_at_startup(self):
    self.enterContext(patch.dict(os.environ, CUSTIN_MPC_V50="1", CUSTIN_BRAKE_PROFILE="1"))
    params = self.state.params
    keys = [key for key, _, _ in custin.custin_options()]
    self.assertEqual(keys, ["CustinMpcV50", "CustinBrakeProfile"])
    self.assertEqual(self.read_settings(), (False, False))
    for pair in ((True, False), (True, True), (False, True), (False, False)):
      current = custin_braking.CustinBraking(self.cp)
      previous = (current.v50, current.profile)
      for key, value in zip(keys, pair, strict=True):
        params.put_bool(key, value, block=True)
      for flag in (ParamKeyFlag.CLEAR_ON_ONROAD_TRANSITION, ParamKeyFlag.CLEAR_ON_OFFROAD_TRANSITION, ParamKeyFlag.CLEAR_ON_MANAGER_START):
        params.clear_all(flag)
      current.reset()
      self.assertEqual((current.v50, current.profile), previous)
      self.assertEqual(self.read_settings(), pair)

  def test_custin10_upgrade_and_next_boot(self):
    params = self.state.params
    params.put("Version", "2026.12.18-custin10", block=True)
    for speed, profile in ((False, False), (False, True), (True, False), (True, True)):
      with self.subTest(speed=speed, profile=profile):
        params.put_bool("CustinMpcV50", speed, block=True)
        params.put_bool("CustinBrakeProfile", profile, block=True)
        run_migration(params)
        self.assertEqual(self.read_settings(), (speed, profile and not speed))

    # The manager records the installed version before the user can change settings.
    params.put("Version", "2026.12.21-custin11", block=True)
    params.put_bool("CustinBrakeProfile", True, block=True)
    run_migration(params)
    self.assertEqual(self.read_settings(), (True, True))

  def test_desktop_replay_overrides(self):
    self.state.params.put_bool("CustinMpcV50", True, block=True)
    with patch.object(custin_braking, "PC", True), patch.dict(os.environ, CUSTIN_MPC_V50="0", CUSTIN_BRAKE_PROFILE="1"):
      self.assertEqual(self.read_settings(), (False, True))
    self.assertEqual(self.read_settings(), (True, False))

  def test_eligibility_and_onroad_lock(self):
    self.assertTrue(custin.can_edit())
    for obj, field, value in ((self.state, "is_offroad", lambda: False), (self.state, "engaged", True),
                              (self.state, "has_longitudinal_control", False), (self.cp, "radarUnavailable", True),
                              (self.cp, "carFingerprint", "other"), (self.state, "CP", None)):
      with patch.object(obj, field, value):
        self.assertFalse(custin.can_edit())
        self.assertTrue(custin.disabled_reason())

  def test_old_native_registry(self):
    with patch.object(Params, "check_key", side_effect=UnknownKeyName):
      self.assertEqual(custin.custin_options(), ())
      self.assertEqual(self.read_settings(), (False, False))
