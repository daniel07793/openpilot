import fcntl
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from opendbc.car.structs import car
from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.sunnypilot import commalive, commalive_setup


class TestCommaLiveSetting(OpenpilotTestCase):
  def setUp(self):
    self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "commalive"
    self.flag = self.root / "enabled"
    self.state = SimpleNamespace(ignition=False, engaged=False, is_offroad=lambda: True, params=Params())
    self.state.params.put_bool("IsOffroad", True, block=True)
    self.enterContext(patch.object(commalive, "ROOT", self.root))
    self.enterContext(patch.object(commalive, "ui_state", self.state))
    self.setting = commalive.CommaLiveSetting()

  def install(self):
    for name in ("app/vehicle/start.sh", "app/vehicle/watch.py", "app/server.py", "options",
                 "credentials/cert.pem", "credentials/key.pem", "credentials/pair.json"):
      path = self.root / name
      path.parent.mkdir(parents=True, exist_ok=True)
      path.touch()
    (self.root / "owner").write_text("CommaLive Box v1\n")
    (self.root / "app/vehicle/start.sh").chmod(0o700)

  def test_absent_and_incomplete(self):
    self.setting.set_enabled(True)
    self.assertFalse(self.setting.can_edit())
    self.assertFalse(self.root.exists())
    self.install()
    (self.root / "credentials/pair.json").unlink()
    self.setting.set_enabled(True)
    self.assertFalse(self.flag.exists())
    self.assertTrue(self.setting.failed)
    self.flag.touch()
    self.setting.set_enabled(False)
    self.assertFalse(self.flag.exists())

  def test_external_and_ui_changes(self):
    self.install()
    self.setting.refresh()
    self.assertTrue(self.setting.can_edit())
    self.assertFalse(self.setting.enabled)
    self.flag.write_text("1")
    self.setting.refresh(force=True)
    self.assertTrue(self.setting.enabled)
    self.setting.set_enabled(False)
    self.assertFalse(self.flag.exists())
    self.setting.set_enabled(True)
    self.assertEqual(self.flag.read_text(), "1")
    self.assertEqual((self.root / "options").read_bytes(), b"")
    self.flag.unlink()
    self.setting.refresh(force=True)
    self.assertFalse(self.setting.enabled)

  def test_parked_only(self):
    self.install()
    for field, value in (("ignition", True), ("engaged", True), ("is_offroad", lambda: False)):
      with patch.object(self.state, field, value):
        self.setting.set_enabled(True)
        self.assertFalse(self.flag.exists())
    self.state.params.put_bool("IsOffroad", False, block=True)
    self.setting.set_enabled(True)
    self.assertFalse(self.flag.exists())

  def test_busy_and_invalid_install(self):
    self.install()
    with (self.root / "manage.lock").open("a") as lock:
      fcntl.flock(lock, fcntl.LOCK_EX)
      self.setting.set_enabled(True)
      self.assertTrue(self.setting.failed)
      self.assertFalse(self.flag.exists())
    start = self.root / "app/vehicle/start.sh"
    start.rename(start.with_suffix(".backup"))
    start.symlink_to(start.with_suffix(".backup"))
    self.setting.set_enabled(True)
    self.assertFalse(self.flag.exists())

  def test_auto_upgrade_preserves_disabled_state(self):
    with patch.object(commalive, "start_job") as job:
      commalive.auto_update()
      job.assert_not_called()
      self.install()
      with patch.object(self.state, "is_offroad", lambda: False):
        commalive.auto_update()
      job.assert_not_called()
      commalive.auto_update()
      job.assert_called_once_with("auto")
      self.assertFalse(self.flag.exists())
      for marker in (".hold", commalive.MARKER):
        path = self.root / "app" / marker
        path.touch()
        commalive.auto_update()
        path.unlink()
      job.assert_called_once_with("auto")


class TestCabinViewSetting(OpenpilotTestCase):
  name = "cabin"
  make = staticmethod(commalive.cabin_view_setting)

  def setUp(self):
    self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "commalive"
    self.flag = self.root / self.name
    self.version = commalive_setup.install.VERSION
    self.enterContext(patch.object(commalive, "ROOT", self.root))
    self.enterContext(patch.object(commalive, "_installed", lambda: self.root.is_dir()))
    # Works while driving too: it is used as a mirror
    self.enterContext(patch.object(commalive, "pairing_available", lambda: False))
    self.enterContext(patch.object(commalive, "setup_available", lambda: False))
    self.enterContext(patch.object(commalive_setup.install, "app_version", lambda app: self.version))
    self.setting = self.make()

  def open_page(self):
    self.root.mkdir(exist_ok=True)
    self.setting.refresh(force=True)

  def test_applies_at_once_and_remembers_off(self):
    self.open_page()
    self.assertFalse(self.setting.enabled)
    self.assertTrue(self.setting.can_edit())
    self.setting.set_enabled(True)
    self.assertTrue(self.setting.enabled)
    self.assertEqual(self.flag.read_text(), "1")
    self.setting.set_enabled(False)
    self.assertFalse(self.setting.enabled)
    self.assertEqual(self.flag.read_text(), "0")

  def test_needs_a_viewer_that_knows_the_switch(self):
    self.setting.refresh(force=True)
    self.setting.set_enabled(True)
    self.assertFalse(self.setting.can_edit() or self.root.exists())
    self.version = "0.9.17"
    self.open_page()
    self.setting.set_enabled(True)
    self.assertFalse(self.setting.can_edit() or self.flag.exists())
    # Left on before the previous version was restored
    self.flag.write_text("1")
    self.open_page()
    self.assertTrue(self.setting.can_edit())
    self.setting.set_enabled(False)
    self.assertEqual(self.flag.read_text(), "0")

  def test_other_file_contents_mean_off(self):
    self.open_page()
    target = self.root / "other"
    target.write_text("1")
    self.flag.symlink_to(target)
    self.setting.refresh(force=True)
    self.assertFalse(self.setting.enabled)
    self.setting.set_enabled(True)
    self.assertFalse(self.flag.is_symlink())
    self.assertTrue(self.setting.enabled)
    for data in ("", "0", "11"):
      self.flag.write_text(data)
      self.setting.refresh(force=True)
      self.assertFalse(self.setting.enabled)

  def test_write_failure(self):
    self.open_page()
    with patch.object(commalive, "atomic_write", side_effect=OSError):
      self.setting.set_enabled(True)
    self.assertTrue(self.setting.failed)
    self.assertFalse(self.setting.enabled)

  def test_leaves_the_other_permit_alone(self):
    self.open_page()
    self.setting.set_enabled(True)
    self.assertEqual([p.name for p in self.root.iterdir()], [self.name])


class TestRecordingsSetting(TestCabinViewSetting):
  name = "history"
  make = staticmethod(commalive.recordings_setting)


class TestPairingAvailable(OpenpilotTestCase):
  SERVICES = ("carState", "selfdriveState", "selfdriveStateSP")

  def setUp(self):
    self.car = SimpleNamespace(gearShifter=car.CarState.GearShifter.park, standstill=True, vEgo=0.)
    self.sm = MagicMock(valid=dict.fromkeys(self.SERVICES, True), recv_time=dict.fromkeys(self.SERVICES, time.monotonic() + 60))
    self.selfdrive, self.mads = SimpleNamespace(enabled=False), SimpleNamespace(enabled=False, active=False)
    self.sm.__getitem__.side_effect = {"carState": self.car, "selfdriveState": self.selfdrive,
                                       "selfdriveStateSP": SimpleNamespace(mads=self.mads)}.__getitem__
    self.state = SimpleNamespace(ignition=True, engaged=False, started=True, is_offroad=lambda: not self.state.started, params=Params(), sm=self.sm)
    self.state.params.put_bool("IsOffroad", False, block=True)
    self.enterContext(patch.object(commalive, "ui_state", self.state))

  def test_stopped_in_park(self):
    self.assertTrue(commalive.pairing_available())
    self.assertFalse(commalive.setup_available())
    self.assertFalse(commalive.CommaLiveSetting().can_edit())

  def test_moving_engaged_or_other_gear(self):
    gears = car.CarState.GearShifter
    for target, field, values in ((self.car, "gearShifter", (gears.unknown, gears.drive, gears.neutral, gears.reverse)),
                                  (self.car, "standstill", (False,)), (self.car, "vEgo", (0.1, -0.1, 5.)),
                                  (self.selfdrive, "enabled", (True,)), (self.mads, "active", (True,)),
                                  (self.state, "started", (False,))):
      for value in values:
        with self.subTest(field=field, value=value), patch.object(target, field, value):
          self.assertFalse(commalive.pairing_available())
    self.assertTrue(commalive.pairing_available())

  def test_mads_paused_in_park(self):
    # The usual state after a drive.
    self.mads.enabled = self.state.engaged = True
    self.assertTrue(commalive.pairing_available())
    self.assertFalse(commalive.setup_available())

  def test_missing_or_stale_messages(self):
    for service in self.SERVICES:
      for messages, value in ((self.sm.valid, False), (self.sm.recv_time, 0.), (self.sm.recv_time, time.monotonic() - commalive.MAX_AGE)):
        with self.subTest(service=service, value=value), patch.dict(messages, {service: value}):
          self.assertFalse(commalive.pairing_available())
    self.assertTrue(commalive.pairing_available())

  def test_offroad(self):
    self.state.started = self.state.ignition = False
    self.assertFalse(commalive.pairing_available())
    self.state.params.put_bool("IsOffroad", True, block=True)
    self.assertTrue(commalive.pairing_available() and commalive.setup_available())


class TestSetupDialog(OpenpilotTestCase):
  def setUp(self):
    self.maintenance, self.pairing = False, True
    self.enterContext(patch.object(commalive, "setup_available", lambda: self.maintenance))
    self.enterContext(patch.object(commalive, "pairing_available", lambda: self.pairing))
    self.job = self.enterContext(patch.object(commalive, "start_job"))
    self.session = self.enterContext(patch.object(commalive_setup, "Pairing"))
    self.session.return_value.poll.return_value = None
    self.enterContext(patch.object(commalive_setup, "device", MagicMock(awake=True)))
    self.enterContext(patch.object(commalive_setup, "gui_app", MagicMock()))
    self.enterContext(patch.object(commalive_setup.install, "wifi"))
    self.dialog = commalive_setup.SetupDialog()
    self.enterContext(patch.object(self.dialog, "_refresh"))

  def test_only_pairing_while_onroad(self):
    for action in ("install", "update", "rollback", "confirm", "wait"):
      self.dialog._go("home")
      self.dialog._go(action)
      self.assertEqual(self.dialog.page, "closed")
    self.job.assert_not_called()
    self.dialog._go("pair")
    self.dialog._update_state()
    self.assertEqual(self.dialog.page, "pair")
    self.session.assert_called_once_with(commalive.ROOT, commalive.pairing_available)

  def test_leaving_park_ends_pairing(self):
    self.dialog._go("pair")
    self.pairing = False
    self.dialog._update_state()
    self.assertEqual(self.dialog.page, "closed")
    self.assertIsNone(self.dialog.pairing)
    self.session.return_value.close.assert_called_once_with()

  def test_maintenance_offroad(self):
    self.maintenance = True
    for action in ("install", "update", "rollback"):
      self.dialog._go(action)
      self.assertEqual(self.dialog.page, "wait")
      self.job.assert_called_with(action)
