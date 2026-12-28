"""Control of the CommaLive viewer. Everything but pairing and the AI Box permissions is offroad only."""
import fcntl
import os
import time
from collections.abc import Callable
from pathlib import Path

from opendbc.car.structs import car
from openpilot.common.swaglog import cloudlog
from openpilot.common.utils import atomic_write
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.sunnypilot.system.commalive.bundle import MARKER
from openpilot.system.ui.lib.multilang import tr

ROOT = Path("/data/commalive")
MAX_AGE = 1.  # seconds


def _owned(path: Path) -> bool:
  return not path.is_symlink() and path.stat().st_uid == os.geteuid()


def _installed() -> bool:
  owner = ROOT / "owner"
  start = ROOT / "app/vehicle/start.sh"
  return (_owned(ROOT) and _owned(owner) and owner.is_file() and owner.read_bytes() == b"CommaLive Box v1\n"
          and _owned(ROOT / "app") and _owned(start.parent) and _owned(start) and start.is_file() and os.access(start, os.X_OK))


def _parked() -> bool:
  return ui_state.is_offroad() and not ui_state.engaged and not ui_state.ignition


class CommaLiveSetting:
  def __init__(self):
    self.enabled = False
    self.installed = False
    self.failed = False
    self._next_check = 0.

  def refresh(self, force: bool = False) -> bool:
    now = time.monotonic()
    if not force and (now < self._next_check or not _parked()):
      return False
    self._next_check = now + 2.
    self.installed = self.enabled = False
    try:
      self.installed = _installed()
      flag = ROOT / "enabled"
      self.enabled = self.installed and flag.is_file() and _owned(flag)
    except OSError:
      pass
    return True

  def can_edit(self) -> bool:
    return self.installed and _parked()

  def status(self) -> str:
    if self.failed:
      return tr("Unable to change setting")
    if not self.installed:
      return tr("Install CommaLive first")
    if not _parked():
      return tr("Turn the vehicle off to change this setting.")
    return tr("Start on next boot")

  def set_enabled(self, enabled: bool):
    self.failed = False
    try:
      if not _parked() or not _installed():
        return
      # Use the same non-blocking lock and enable file as vehicle.sh.
      with open(ROOT / "manage.lock", "a", opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW, 0o600)) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not _parked() or not ui_state.params.get_bool("IsOffroad") or not _installed():
          self.failed = True
          return
        flag = ROOT / "enabled"
        if enabled:
          if not all((ROOT / name).is_file() for name in ("options", "credentials/cert.pem", "credentials/key.pem",
                                                         "credentials/pair.json", "app/server.py", "app/vehicle/watch.py")):
            self.failed = True
            return
          with atomic_write(str(flag), overwrite=True) as f:
            f.write("1")
        else:
          flag.unlink(missing_ok=True)
    except OSError:
      self.failed = True
      cloudlog.warning("Could not update CommaLive startup setting")
    finally:
      self.refresh(force=True)


class PermitSetting:
  """What a paired AI Box may use. The viewer reads the file for every request, so a change applies at once, also while driving."""
  def __init__(self, name: str, allowed: Callable[[], str]):
    self.name = name
    self.allowed = allowed
    self.enabled = False
    self.installed = False
    self.supported = False
    self.failed = False
    self._next_check = 0.

  def refresh(self, force: bool = False) -> bool:
    now = time.monotonic()
    if not force and now < self._next_check:
      return False
    self._next_check = now + 2.
    self.installed = self.enabled = False
    try:
      self.installed = _installed()
      if force:
        # An older viewer ignores the switch. Reading the version hashes files, so only do it when the page opens.
        from openpilot.sunnypilot.system.commalive import install
        self.supported = self.installed and install.app_version(ROOT / "app") == install.VERSION
      flag = ROOT / self.name
      self.enabled = self.installed and flag.is_file() and _owned(flag) and flag.read_bytes().strip() == b"1"
    except (OSError, ValueError):
      pass
    return True

  def can_edit(self) -> bool:
    # It can be turned off even when the viewer does not know the switch
    return self.installed and (self.enabled or self.supported)

  def status(self) -> str:
    if self.failed:
      return tr("Unable to change setting")
    if not self.installed:
      return tr("Install CommaLive first")
    if self.enabled:
      return self.allowed()
    return tr("Off") if self.supported else tr("Update CommaLive first")

  def set_enabled(self, enabled: bool):
    self.failed = False
    try:
      if _installed() and (self.supported or not enabled):
        # Keep the file when turned off. Without one, an update turns it on.
        with atomic_write(str(ROOT / self.name), overwrite=True) as f:
          f.write("1" if enabled else "0")
    except OSError:
      self.failed = True
      cloudlog.warning(f"Could not update CommaLive {self.name} setting")
    finally:
      self._next_check = 0.
      self.refresh()


def cabin_view_setting() -> PermitSetting:
  # A mirror while driving
  return PermitSetting("cabin", lambda: tr("AI Box can show it"))


def recordings_setting() -> PermitSetting:
  # The road camera and the trip summaries (speed, braking and assistance, without GPS)
  return PermitSetting("history", lambda: tr("AI Box can read videos and trips"))


def setup_available() -> bool:
  return _parked() and ui_state.params.get_bool("IsOffroad")


def _stopped_in_park() -> bool:
  # Missing, invalid or stale messages count as moving. MADS stays enabled but paused in Park after a drive, so check that it is not steering.
  sm = ui_state.sm
  now = time.monotonic()
  if not ui_state.started or not all(sm.valid[s] and now - sm.recv_time[s] < MAX_AGE for s in ("carState", "selfdriveState", "selfdriveStateSP")):
    return False
  if sm["selfdriveState"].enabled or sm["selfdriveStateSP"].mads.active:
    return False
  CS = sm["carState"]
  return CS.gearShifter == car.CarState.GearShifter.park and CS.standstill and abs(CS.vEgo) < 0.1


def pairing_available() -> bool:
  # The AI Box may only have power with the vehicle on. Installing and updating still use setup_available.
  return _stopped_in_park() or setup_available()


def auto_update():
  # Called only at UI startup and on driving-state transitions. Never run the installer in the UI thread.
  try:
    if not ui_state.is_offroad() or not (ROOT / "app").is_dir() or (ROOT / "app/.hold").exists():
      return
    if not (ROOT / "app" / MARKER).is_file():
      start_job("auto")
  except (OSError, RuntimeError):
    cloudlog.warning("Could not schedule CommaLive maintenance")


def start_job(action: str):
  from concurrent.futures import Future
  import subprocess
  import sys
  import threading
  from openpilot.common.basedir import BASEDIR

  result: Future[bool] = Future()

  def worker():
    try:
      command = [sys.executable, "-B", "-m", "openpilot.sunnypilot.system.commalive.install", action]
      run = subprocess.run(command, cwd=BASEDIR, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
      if run.returncode != 0:
        cloudlog.warning("CommaLive maintenance did not complete")
      result.set_result(run.returncode == 0)
    except (OSError, subprocess.TimeoutExpired):
      result.set_result(False)

  threading.Thread(target=worker, daemon=True).start()
  return result


def open_setup():
  if pairing_available():
    from openpilot.selfdrive.ui.sunnypilot.commalive_setup import SetupDialog
    from openpilot.system.ui.lib.application import gui_app
    gui_app.push_widget(SetupDialog())
