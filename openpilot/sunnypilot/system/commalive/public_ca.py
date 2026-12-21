"""Short-lived offroad download of a public CA. Never serve a directory or pairing data."""
import hashlib
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer
import ipaddress
from pathlib import Path
import ssl
import threading
import time

from openpilot.sunnypilot.system.commalive.install import NETWORKS, OFFROAD, checked, wifi


class PublicCA:
  def __init__(self, root: Path):
    host = wifi()
    pem = checked(checked(root / "credentials", True) / "CommaLive-CA.crt").read_text()
    # Re-encode the certificate so a malformed PEM containing other material cannot leak it.
    der = ssl.PEM_cert_to_DER_cert(pem)
    content = ssl.DER_cert_to_PEM_cert(der).encode("ascii")
    self.fingerprint = hashlib.sha256(der).hexdigest().upper()
    self.closed = threading.Event()
    self.expires = time.monotonic() + 180
    available = self.available

    class Handler(BaseHTTPRequestHandler):
      timeout = 1

      def log_message(self, *args, **kwargs):
        pass

      def do_GET(self):
        if self.path != "/ca" or not available() or not any(ipaddress.ip_address(self.client_address[0]) in n for n in NETWORKS):
          self.send_error(404)
          return
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Disposition", 'attachment; filename="CommaLive-CA.crt"')
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    self.server = TCPServer((host, 0), Handler)
    self.server.timeout = .25
    self.url = f"http://{host}:{self.server.server_address[1]}/ca"
    threading.Thread(target=self.run, daemon=True).start()

  def available(self) -> bool:
    try:
      return not self.closed.is_set() and time.monotonic() < self.expires and OFFROAD.read_bytes() == b"1"
    except OSError:
      return False

  def run(self):
    with self.server:
      while self.available():
        self.server.handle_request()
    self.closed.set()

  def close(self):
    self.closed.set()
