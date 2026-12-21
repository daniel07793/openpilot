import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch

from openpilot.sunnypilot.system.commalive import install, pairing


class TestPairing(TestCase):
  ready = b'{"event":"ready","code":"012345","ttl":120}\n'

  def setUp(self):
    self.stack = contextlib.ExitStack()
    self.addCleanup(self.stack.close)
    self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
    (self.root / "owner").write_bytes(install.OWNER)
    self.flag = self.root / "offroad"
    self.flag.write_bytes(b"1")
    self.stack.enter_context(patch.object(install, "OFFROAD", self.flag))
    self.stack.enter_context(patch.object(install, "app_version", return_value=install.VERSION))
    self.start = self.stack.enter_context(patch.object(pairing.subprocess, "Popen"))

  def session(self):
    read, write = os.pipe()
    self.writer = self.stack.enter_context(os.fdopen(write, "wb", buffering=0))
    self.process = Mock(stdin=io.BytesIO(), stdout=os.fdopen(read, "rb", buffering=0))
    self.start.return_value = self.process
    session = pairing.Pairing(self.root)
    self.stack.callback(session.close)
    return session

  def test_fragmented_input_and_clear_on_completion(self):
    session = self.session()
    self.writer.write(self.ready[:20])
    self.assertIsNone(session.poll())
    self.assertFalse(session.code)
    self.writer.write(self.ready[20:])
    self.assertIsNone(session.poll())
    self.assertEqual(session.code, "012345")
    self.assertEqual(session.seconds(), 120)
    self.writer.write(b'{"event":"paired"}\n')
    self.assertEqual(session.poll(), "paired")
    self.assertFalse(session.code)
    self.assertTrue(self.process.stdin.closed and self.process.stdout.closed)

  def test_terminal_events_and_coalesced_lines(self):
    for event in ("locked", "expired", "paired"):
      session = self.session()
      self.writer.write(self.ready + json.dumps({"event": event}).encode() + b"\n")
      self.assertEqual(session.poll(), event)
      self.assertFalse(session.code)
    for reason in ("wifi", "busy", "credentials", "internal", "unexpected"):
      session = self.session()
      self.writer.write(json.dumps({"event": "error", "reason": reason}).encode() + b"\n")
      self.assertEqual(session.poll(), reason if reason in ("wifi", "busy", "credentials") else "error")

  def test_reject_invalid_input(self):
    for payload in (self.ready.replace(b"012345", b"12345"), self.ready.replace(b"012345", b"12345A"),
                    self.ready.replace(b'"012345"', b"123456"), self.ready.replace(b"120", b"0"),
                    b'{"event":"paired"}\n', b"not json\n", b"x"*513, self.ready * 2, b"\xff\n"):
      session = self.session()
      self.writer.write(payload)
      self.assertEqual(session.poll(), "error")
      self.assertFalse(session.code)
      self.assertTrue(self.process.stdin.closed)

  def test_expiry_eof_and_manual_cancel(self):
    session = self.session()
    session.deadline = 0.
    self.assertEqual(session.poll(), "error")
    session = self.session()
    self.writer.close()
    self.assertEqual(session.poll(), "error")
    for cancel in (True, False):
      session = self.session()
      self.writer.write(self.ready)
      self.assertIsNone(session.poll())
      if cancel:
        session.close()
      else:
        session.deadline = 0.
        self.assertEqual(session.poll(), "expired")
      self.assertFalse(session.code)
      self.assertTrue(self.process.stdin.closed)

  def test_onroad_before_and_during_session(self):
    self.flag.write_bytes(b"0")
    with self.assertRaises(ValueError):
      pairing.Pairing(self.root)
    self.start.assert_not_called()
    self.flag.write_bytes(b"1")
    session = self.session()
    self.writer.write(self.ready)
    self.assertIsNone(session.poll())
    self.flag.write_bytes(b"0")
    self.assertEqual(session.poll(), "error")
    self.assertFalse(session.code)
    self.assertTrue(self.process.stdin.closed)
