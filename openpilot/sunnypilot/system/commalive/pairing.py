"""Offroad-only CommaLive pairing window. The helper owns the lock, network and credentials."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

from openpilot.sunnypilot.system.commalive import install


def _reap(process: subprocess.Popen):
  # Closing stdin requests cancellation. Keep waits out of the UI thread.
  try:
    process.wait(timeout=0.5)
  except subprocess.TimeoutExpired:
    process.kill()
    process.wait()


class Pairing:
  def __init__(self, root: Path):
    install.parked()
    app = install.checked(root, True) / "app"
    install.check(install.checked(root / "owner").read_bytes() == install.OWNER and install.app_version(app) == install.VERSION)
    self.code = ""
    self.deadline = time.monotonic() + 10
    self._buffer = b""
    self._closed = False
    self._process = subprocess.Popen([sys.executable, "-I", "-B", "vehicle/pair.py"], cwd=app, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    try:
      assert self._process.stdout is not None
      os.set_blocking(self._process.stdout.fileno(), False)
    except Exception:
      self.close()
      raise

  def close(self):
    if self._closed:
      return
    self._closed = True
    self.code = ""
    self._buffer = b""
    for stream in (self._process.stdin, self._process.stdout):
      if stream is not None:
        stream.close()
    threading.Thread(target=_reap, args=(self._process,), daemon=True).start()

  def seconds(self) -> int:
    return max(0, math.ceil(self.deadline - time.monotonic()))

  def _event(self, line: bytes) -> str | None:
    data = json.loads(line.decode("utf-8"))
    if not isinstance(data, dict):
      return "error"
    event = data.get("event")
    if event == "ready" and not self.code and data.get("ttl") == 120:
      code = data.get("code")
      if isinstance(code, str) and re.fullmatch("[0-9]{6}", code):
        self.code = code
        self.deadline = time.monotonic() + 120
        return None
    if self.code and event in ("paired", "expired", "locked"):
      return event
    if event == "error" and data.get("reason") in ("wifi", "busy", "credentials"):
      return data["reason"]
    return "error"

  def poll(self) -> str | None:
    if self._closed:
      return "error"
    try:
      install.parked()
      result = self._read()
    except (OSError, ValueError, RecursionError):
      result = "error"
    if result is not None:
      self.close()
    return result

  def _read(self) -> str | None:
    assert self._process.stdout is not None
    chunk = self._process.stdout.read(1024)
    if chunk == b"":
      return "error"
    if chunk:
      self._buffer += chunk
      while b"\n" in self._buffer:
        line, self._buffer = self._buffer.split(b"\n", 1)
        if len(line) > 512:
          return "error"
        result = self._event(line)
        if result is not None:
          return result
      if len(self._buffer) > 512:
        return "error"
    if not self.seconds():
      return "expired" if self.code else "error"
    return None
