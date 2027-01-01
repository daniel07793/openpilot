import contextlib
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from openpilot.sunnypilot.system.commalive import install as setup

# Runs the permission that the bundled server.py itself hands to its trip archive. Prints the response for /journeys.
TRIPS = """
import ast, json, sys
from pathlib import Path
from types import SimpleNamespace as Data
sys.path.insert(0, ".")
import server
from journeys import JourneyArchive
call, = (n for n in ast.walk(ast.parse(Path("server.py").read_text())) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "JourneyArchive")
names = {**vars(server), "server": Data(history_permit=Path(sys.argv[1])), "args": Data(trip_history=sys.argv[2] == "1")}
allowed = eval(compile(ast.Expression(call.args[1]), "server.py", "eval"), names)
codes = []
handler = Data(send_error=codes.append, headers_for=lambda *_: codes.append(200), wfile=Data(write=lambda _: None))
JourneyArchive(".", allowed).serve(handler, "/journeys")
print(json.dumps(codes))
"""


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
    self.assertEqual((self.root / "options").read_text(), "--gps")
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
    self.make_previous(app, "0.9.13")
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

  def make_previous(self, app, version="0.9.14"):
    # Older payloads are no longer bundled. Register stand-ins for the files that identify them.
    def stand_in(name, text):
      (app / name).write_text(text)
      return hashlib.sha256(text.encode()).hexdigest()

    (app / setup.MARKER).unlink(missing_ok=True)
    if version in ("0.9.20", "0.9.21", "0.9.22", "0.9.23", "0.9.29", "0.9.36"):
      # Same pairing helper and telemetry as the current release.
      self.stack.enter_context(patch.dict(setup.WATCH, {stand_in("vehicle/watch.py", f"# {version} supervisor\n"): version}))
      return
    self.stack.enter_context(patch.dict(setup.WATCH, {stand_in("vehicle/watch.py", "# old supervisor\n"): "0.9.13"}))
    if version == "0.9.13":
      for name in setup.PAIR_FILES:
        (app / name).unlink()
      return
    self.stack.enter_context(patch.dict(setup.HELPERS, {"0.9.13": (stand_in("vehicle/pair.py", "# old helper\n"), setup.PYSRP)}))
    self.stack.enter_context(patch.dict(setup.TELEMETRY, {stand_in("telemetry.py", f"# {version}\n"): version}))

  def test_versions(self):
    self.assertEqual(setup.VERSION, "0.9.54")
    self.assertEqual(setup.PREVIOUS_VERSIONS, {"0.9.5", "0.9.12", "0.9.13", "0.9.14", "0.9.15", "0.9.16", "0.9.17", "0.9.20", "0.9.21", "0.9.22",
                                                "0.9.23", "0.9.29", "0.9.36"})
    self.assertEqual(setup.GPS_OFF_BY_DEFAULT, {"0.9.5", "0.9.12", "0.9.13", "0.9.14"})

  def test_mixed_releases_are_not_recognized(self):
    setup.install("install", self.root)
    app = self.root / "app"
    names = ("vehicle/watch.py", "vehicle/pair.py", "telemetry.py")
    current = {name: (app / name).read_bytes() for name in names}
    self.make_previous(app, "0.9.16")
    old = {name: (app / name).read_bytes() for name in names}
    self.assertEqual(setup.app_version(app), "0.9.16")
    for name in names:
      with self.subTest(name=name):
        (app / name).write_bytes(current[name])
        # Only the current telemetry also belongs to an older release.
        self.assertEqual(setup.app_version(app), "0.9.17" if name == "telemetry.py" else "unknown")
        (app / name).write_bytes(old[name])

  def test_upgrade_pairing_release_and_restore(self):
    setup.install("install", self.root)
    app = self.root / "app"
    self.make_previous(app)
    (self.root / "enabled").write_text("1")
    (self.root / "options").write_text("--gps --history")
    tracked = [self.root / "options", self.root / "enabled", *(self.root / "credentials").iterdir()]
    original = {p: p.read_bytes() for p in tracked}
    self.assertEqual(setup.app_version(app), "0.9.14")
    setup.install("auto", self.root)
    self.assertEqual(setup.app_version(app), setup.VERSION)
    self.assertEqual(setup.app_version(self.root / "previous"), "0.9.14")
    setup.install("rollback", self.root)
    setup.install("auto", self.root)
    self.assertEqual(setup.app_version(app), "0.9.14")
    setup.install("update", self.root)
    self.assertEqual(setup.app_version(app), setup.VERSION)
    self.assertEqual({p: p.read_bytes() for p in tracked}, original)

  def test_upgrade_adds_gps_once(self):
    setup.install("install", self.root)
    app, options = self.root / "app", self.root / "options"
    self.make_previous(app)
    for before, after in (("", "--gps"), ("--history", "--history --gps"), ("--gps --history", "--gps --history")):
      options.write_text(before)
      with patch.object(setup, "activate", side_effect=OSError), self.assertRaises(OSError):
        setup.install("update", self.root)
      self.assertEqual(options.read_text(), before)
      setup.install("update", self.root)
      self.assertEqual(options.read_text(), after)
      self.assertFalse((self.root / "enabled").exists())
      # Turned off by the owner on this release: leave it off.
      options.write_text("--history")
      setup.install("auto", self.root)
      setup.install("update", self.root)
      self.assertEqual(options.read_text(), "--history")
      setup.install("rollback", self.root)
      self.assertEqual(options.read_text(), "--history")

  def test_upgrade_from_gps_default_keeps_choice(self):
    setup.install("install", self.root)
    app, options = self.root / "app", self.root / "options"
    for version in ("0.9.36", "0.9.29", "0.9.23", "0.9.22", "0.9.21", "0.9.20", "0.9.15", "0.9.16", "0.9.17"):
      self.make_previous(app, version)
      for choice in ("", "--history", "--gps --history"):
        with self.subTest(version=version, choice=choice):
          options.write_text(choice)
          self.assertEqual(setup.app_version(app), version)
          setup.install("update", self.root)
          self.assertEqual(setup.app_version(app), setup.VERSION)
          self.assertEqual(options.read_text(), choice)
          setup.install("rollback", self.root)
          self.assertEqual(options.read_text(), choice)

  def test_permits_are_offered_once(self):
    setup.install("install", self.root)
    app, permits = self.root / "app", [self.root / name for name in ("cabin", "history")]
    self.assertEqual([(p.read_text(), p.stat().st_mode & 0o777) for p in permits], [("1", 0o600)] * 2)
    # Recordings are allowed by their own file, never through the options.
    self.assertEqual((self.root / "options").read_text(), "--gps")
    self.make_previous(app, "0.9.20")
    for permit in permits:
      permit.unlink()
    with patch.object(setup, "activate", side_effect=OSError), self.assertRaises(OSError):
      setup.install("auto", self.root)
    self.assertFalse(any(p.exists() for p in permits))
    setup.install("auto", self.root)
    self.assertEqual([p.read_text() for p in permits], ["1", "1"])
    # Turned off by the owner: updates and reinstalling leave it off. Only a missing file is written.
    for permit, other in (permits, permits[::-1]):
      with self.subTest(permit=permit.name):
        permit.write_text("0")
        other.unlink()
        setup.install("rollback", self.root)
        setup.install("update", self.root)
        self.assertEqual((permit.read_text(), other.read_text()), ("0", "1"))
        app.rename(self.root / f"removed-{permit.name}")
        setup.install("install", self.root)
        self.assertEqual((permit.read_text(), other.read_text()), ("0", "1"))
        self.make_previous(app, "0.9.20")
        setup.install("update", self.root)

  def test_recordings_switch_decides_on_trips(self):
    app, permit = self.root / "app", self.root / "history"
    self.root.mkdir()
    setup.unpack(app)
    # Without the file, --trip-history in the options decides.
    for state, option, code in (("1", False, 200), ("0", False, 403), ("1", True, 200), ("0", True, 403), (None, False, 403), (None, True, 200)):
      with self.subTest(state=state, option=option):
        permit.unlink(missing_ok=True)
        if state is not None:
          permit.write_text(state)
        output = subprocess.check_output([sys.executable, "-I", "-B", "-c", TRIPS, permit, str(int(option))], cwd=app, timeout=10)
        self.assertEqual(json.loads(output), [code])

  def test_reinstall_keeps_existing_options(self):
    setup.install("install", self.root)
    options = self.root / "options"
    for before, after in (("--history", "--history"), (None, "--gps")):
      (self.root / "app").rename(self.root / f"removed{before}")
      options.unlink() if before is None else options.write_text(before)
      setup.install("install", self.root)
      self.assertEqual(options.read_text(), after)

  def test_manual_install_is_not_replaced(self):
    setup.install("install", self.root)
    app = self.root / "app"
    (app / setup.MARKER).unlink()
    before = app.stat().st_ino
    self.assertEqual(setup.app_version(app), setup.VERSION)
    for action in ("auto", "update"):
      setup.install(action, self.root)
    self.assertEqual(app.stat().st_ino, before)
    self.assertFalse((self.root / "previous").exists())

  def test_unrecognized_telemetry_is_not_overwritten(self):
    setup.install("install", self.root)
    app = self.root / "app"
    telemetry = app / "telemetry.py"
    telemetry.write_bytes(b"# edited\n")
    self.assertEqual(setup.app_version(app), "unknown")
    for action in ("auto", "update"):
      with self.assertRaises(ValueError):
        setup.install(action, self.root)
    self.assertEqual(telemetry.read_bytes(), b"# edited\n")
    telemetry.unlink()
    self.assertEqual(setup.app_version(app), "unknown")
