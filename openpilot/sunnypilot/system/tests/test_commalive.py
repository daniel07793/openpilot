import contextlib
import hashlib
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from openpilot.sunnypilot.system.commalive import install as setup


class TestViewer(TestCase):
  def setUp(self):
    self.stack = contextlib.ExitStack()
    self.addCleanup(self.stack.close)
    temp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
    self.root = temp / "viewer"
    self.offroad = temp / "offroad"
    self.offroad.write_bytes(b"1")
    self.stack.enter_context(patch.object(setup, "OFFROAD", self.offroad))
    self.stack.enter_context(patch.object(setup, "wifi", return_value="192.168.42.2"))

  def test_automatic_skips_missing_or_onroad(self):
    setup.install("auto", self.root)
    self.assertFalse(self.root.exists())
    self.offroad.write_bytes(b"0")
    with self.assertRaises(ValueError):
      setup.install("install", self.root)
    self.assertFalse(self.root.exists())

  def test_first_install_disabled_and_idempotent(self):
    setup.install("install", self.root)
    creds = self.root / "credentials"
    self.assertFalse((self.root / "enabled").exists())
    self.assertEqual((self.root / "options").read_bytes(), b"")
    self.assertEqual(setup.app_version(self.root / "app"), setup.VERSION)
    self.assertEqual({p.name for p in creds.iterdir()}, {"pair.json", "cert.pem", "key.pem", "CommaLive-CA.crt"})
    before = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in creds.iterdir()}
    setup.install("auto", self.root)
    self.assertTrue(all(hashlib.sha256((creds / name).read_bytes()).digest() == digest for name, digest in before.items()))

  def test_staging_failure_never_activates(self):
    with patch.object(setup, "DIGEST", "incorrect"), self.assertRaises(ValueError):
      setup.install("install", self.root)
    self.assertFalse(self.root.exists())

  def test_switch_and_restore_on_failed_verification(self):
    setup.install("install", self.root)
    setup.unpack(self.root / "previous")
    old = (self.root / "app").stat().st_ino
    with patch.object(setup, "sync_directory", side_effect=OSError), self.assertRaises(OSError):
      setup.activate(self.root, self.root / "previous", setup.VERSION)
    self.assertEqual((self.root / "app").stat().st_ino, old)

  def test_failed_upgrade_keeps_both_installed_versions(self):
    setup.install("install", self.root)
    current, previous = self.root / "app", self.root / "previous"
    setup.unpack(previous)
    original = current.stat().st_ino, previous.stat().st_ino
    version = setup.app_version

    def simulate_old(app):
      return "0.9.12" if app.stat().st_ino == original[0] else version(app)

    with patch.object(setup, "app_version", simulate_old), patch.object(setup, "sync_directory", side_effect=OSError), self.assertRaises(OSError):
      setup.install("auto", self.root)
    self.assertEqual((current.stat().st_ino, previous.stat().st_ino), original)
    self.assertFalse((self.root / "enabled").exists())

  def test_upgrade_legacy_without_ca_and_restore(self):
    setup.install("install", self.root)
    app = self.root / "app"
    for name in setup.PAIR_FILES:
      (app / name).unlink()
    (app / setup.MARKER).rename(app / ".custin-0.9.13")
    (self.root / "credentials/CommaLive-CA.crt").unlink()
    (self.root / "enabled").write_text("1")
    (self.root / "options").write_text("--gps --history")
    tracked = [self.root / "options", self.root / "enabled", *(self.root / "credentials").iterdir()]
    original = {p: hashlib.sha256(p.read_bytes()).digest() for p in tracked}
    self.assertEqual(setup.app_version(app), "0.9.13")
    setup.install("auto", self.root)
    self.assertEqual(setup.app_version(app), setup.VERSION)
    setup.install("rollback", self.root)
    setup.install("auto", self.root)
    self.assertEqual(setup.app_version(app), "0.9.13")
    setup.install("update", self.root)
    self.assertEqual(setup.app_version(app), setup.VERSION)
    self.assertTrue(all(hashlib.sha256(path.read_bytes()).digest() == digest for path, digest in original.items()))

  def test_unrecognized_pairing_helper(self):
    setup.install("install", self.root)
    app = self.root / "app"
    helper = app / "vehicle/pair.py"
    helper.write_bytes(b"")
    self.assertEqual(setup.app_version(app), "unknown")
    helper.unlink()
    self.assertEqual(setup.app_version(app), "unknown")
