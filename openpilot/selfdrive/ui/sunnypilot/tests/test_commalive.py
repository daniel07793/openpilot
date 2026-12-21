import fcntl
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.ui.sunnypilot import commalive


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
      for marker in (".hold", ".custin-0.9.13"):
        path = self.root / "app" / marker
        path.touch()
        commalive.auto_update()
        path.unlink()
      job.assert_called_once_with("auto")
