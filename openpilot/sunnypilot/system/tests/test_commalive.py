import contextlib
import hashlib
import http.client
import ipaddress
import ssl
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit

from openpilot.sunnypilot.system.commalive import install as setup, public_ca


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
    url = setup.pairing_url(self.root)
    self.assertTrue(url.startswith("https://192.168.42.2:8767/#"))
    setup.install("auto", self.root)
    self.assertTrue(url == setup.pairing_url(self.root))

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

  def test_offroad_download_is_only_the_public_ca(self):
    setup.install("install", self.root)
    self.stack.enter_context(patch.object(public_ca, "OFFROAD", self.offroad))
    self.stack.enter_context(patch.object(public_ca, "wifi", return_value="127.0.0.1"))
    self.stack.enter_context(patch.object(public_ca, "NETWORKS", (ipaddress.IPv4Network("127.0.0.0/8"),)))
    ca = public_ca.PublicCA(self.root)
    self.addCleanup(ca.close)
    url = urlsplit(ca.url)
    for target in ("/", "/credentials", "/key.pem", "/pair.json", "/ca"):
      with contextlib.closing(http.client.HTTPConnection("127.0.0.1", url.port, timeout=2)) as client:
        client.request("GET", target)
        response = client.getresponse()
        self.assertEqual(response.status, 200 if target == "/ca" else 404)
        if target == "/ca":
          data = response.read()
          self.assertEqual(data, (self.root / "credentials/CommaLive-CA.crt").read_bytes())
          self.assertEqual(ca.fingerprint, hashlib.sha256(ssl.PEM_cert_to_DER_cert(data.decode())).hexdigest().upper())
    self.offroad.write_bytes(b"0")
    self.assertTrue(ca.closed.wait(2))
