"""Offline CommaLive installation. Invoked in a separate low-priority process."""
import ctypes
import fcntl
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
from datetime import date
import socket
import ssl
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

from openpilot.sunnypilot.system.commalive.bundle import BUNDLE, FILES, MARKER, VERSION

ROOT = Path("/data/commalive")
OFFROAD = Path("/data/params/d/IsOffroad")
OWNER = b"CommaLive Box v1\n"
# The owner wants vehicle GPS offered to paired boxes by default. The route stays opt-in. Recordings and trips share their own permit file.
DEFAULT_OPTIONS = "--gps"
DIGEST = "9b1e832fe2042133e2f5cbfbba432d0682d59b38a20820c0fb951d5e78ee145f"
WATCH = {
  "6b23834c7f4139bf53823e98c3c42ba377f9f2f4ffcd68fc45c1a43a8b409796": "0.9.5",
  "24ac27d6cdcff5e2cff897ff5b14012cc63f0e2643360298ff46e0c514c408a1": "0.9.12",
  "e19c970054d844b51dcc6992477f5fa0927afa91375ed9b24c51762af85b0a3f": "0.9.13",
  "3ce1c898e5848fef82d9361a91c8ddca9dd8190a3190ea3515fb5291533667d9": "0.9.20",
  "4427b27ce3a190c5b4d5fb6a62141cb3ed1afc477f7acfad625b7e672d96cb3c": "0.9.21",
  "5b71be32275d4407c5f7d89e24229f88b43b0168d1d1285ed537bdf0059e8b4b": "0.9.22",
  "a06514b23520304267281b7dd4b08e54748f74e79ded1faa67c7dbba2af7525a": "0.9.23",
  "5754a68487dde92b77e3f47ef28aa6aed1e08e90680b6d31a67395a25456cf84": "0.9.29",
  "51aca40522da89348ca9f1a981bc7ec6f729c23ea075f6e71a24cb37e420f71b": "0.9.36",
  "05590c7a4553cfb4d153a763e8467eb94ba989cc1390ecaf8fcaba5018fc7cb0": "0.9.54",
}
# 0.9.13 to 0.9.17 share a supervisor, and 0.9.14 to 0.9.17 the pairing helper. 0.9.20 to 0.9.54 kept the 0.9.17 telemetry.
TELEMETRY = {
  "136805b18d4a314dbc0aa9f0e0fe9f112495082774ff65daad71dbb3e0cef332": "0.9.14",
  "14e1c89e5d4119903fe76965dfbb19dd3cf27ae18a8c8f4930046e02c90540c3": "0.9.15",
  "042f61d837783487f4685ee747ed36351b293c6fd0bf2664ab9d8343ef470fb9": "0.9.16",
  "e1a3553f5c9f5b554ef097aa9bb8aad8942e20e9004780555edfb6eb79783e2d": "0.9.17",
}
PREVIOUS_VERSIONS = frozenset((*WATCH.values(), *TELEMETRY.values())) - {VERSION}
# These left GPS off by default. On any later release, a missing flag is the owner's choice.
GPS_OFF_BY_DEFAULT = frozenset(("0.9.5", "0.9.12", "0.9.13", "0.9.14"))
PAIR_FILES = ("vehicle/pair.py", "vehicle/_pysrp.py")
PYSRP = "e64340e133bc49fd5b33357f31802484a9a47176712c5bd2e956fe6f161d5611"
# Pairing files by the release that introduced their supervisor.
HELPERS = {
  "0.9.13": ("288cfd3d396d6f12cc608f25888d9504aa7dd4d5cfde50b9b2581797c1b1a8d3", PYSRP),
  "0.9.20": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.21": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.22": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.23": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.29": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.36": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
  "0.9.54": ("36701bc9d3e02ea077b752fdb9adc314431b54246e9fa52dde457387ab18f4c0", PYSRP),
}
NETWORKS = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def check(condition: bool):
  if not condition:
    raise ValueError("CommaLive setup check failed")


def parked():
  check(OFFROAD.read_bytes() == b"1")


def wifi() -> str:
  with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    address = ipaddress.IPv4Address(fcntl.ioctl(sock, 0x8915, b"wlan0".ljust(256, b"\0"))[20:24])
  check(any(address in subnet for subnet in NETWORKS))
  return str(address)


def checked(path: Path, directory: bool = False) -> Path:
  st = path.lstat()
  check((stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o022)
  return path


def app_version(app: Path) -> str:
  watch = checked(checked(checked(app, True) / "vehicle", True) / "watch.py")
  check(watch.stat().st_size < 128 * 1024)
  version = WATCH.get(hashlib.sha256(watch.read_bytes()).hexdigest(), "unknown")
  if version not in HELPERS or (version == "0.9.13" and not any(os.path.lexists(app / name) for name in PAIR_FILES)):
    return version
  # Never run a partial or unrecognized helper.
  for name, digest in zip(PAIR_FILES, HELPERS[version], strict=True):
    path = app / name
    if not path.exists() or checked(path).stat().st_size > 128 * 1024 or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
      return "unknown"
  telemetry = app / "telemetry.py"
  if not telemetry.exists() or checked(telemetry).stat().st_size > 128 * 1024:
    return "unknown"
  release = TELEMETRY.get(hashlib.sha256(telemetry.read_bytes()).hexdigest(), "unknown")
  if version == "0.9.13":
    return release
  return version if release == "0.9.17" else "unknown"


def openssl(*args: str) -> str:
  return subprocess.check_output(["openssl", *args], timeout=10, stderr=subprocess.DEVNULL, text=True)


def create_credentials(dest: Path, ip: str):
  check(any(ipaddress.IPv4Address(ip) in network for network in NETWORKS))
  check(date.today().year >= 2025)
  dest.mkdir(mode=0o700)
  ca, key, cert = (str(dest / name) for name in ("CommaLive-CA.crt", "key.pem", "cert.pem"))
  # Only the public CA and leaf credentials survive provisioning.
  with tempfile.TemporaryDirectory() as tmp:
    issuer, csr, ext = (str(Path(tmp) / name) for name in ("issuer", "request", "ext"))
    flags = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-sha256"]
    openssl("req", "-x509", *flags, "-days", "3650", "-keyout", issuer, "-out", ca, "-subj", "/CN=CommaLive Private CA",
            "-addext", "basicConstraints=critical,CA:true,pathlen:0", "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    openssl("req", "-new", *flags, "-keyout", key, "-out", csr, "-subj", "/CN=CommaLive")
    Path(ext).write_text(f"subjectAltName=IP:{ip}\nbasicConstraints=critical,CA:false\nextendedKeyUsage=serverAuth\nkeyUsage=critical,digitalSignature\n")
    openssl("x509", "-req", "-in", csr, "-CA", ca, "-CAkey", issuer, "-set_serial", "0x" + secrets.token_hex(16),
            "-out", cert, "-days", "365", "-sha256", "-extfile", ext)
    openssl("verify", "-purpose", "sslserver", "-verify_ip", ip, "-CAfile", ca, cert)
  pair = dest / "pair.json"
  pair.write_text(json.dumps({"token": secrets.token_urlsafe(24), "id": secrets.token_hex(16)}))
  pair.chmod(0o600)


def validate_credentials(root: Path):
  creds = checked(root / "credentials", True)
  pairing = checked(creds / "pair.json")
  check(not pairing.stat().st_mode & 0o077)
  data = json.loads(pairing.read_text())
  check(bool(re.fullmatch(r"[a-zA-Z0-9_-]{32}", data["token"]) and re.fullmatch(r"[a-f0-9]{32}", data["id"])))
  # Keep the existing certificate host after DHCP changes.
  san = openssl("x509", "-in", str(checked(creds / "cert.pem")), "-noout", "-ext", "subjectAltName")
  host = re.search(r"(?:DNS:|IP Address:)([a-zA-Z0-9.-]+)", san)
  if host is None:
    raise ValueError("Missing certificate host")
  key = checked(creds / "key.pem")
  check(not key.stat().st_mode & 0o077)
  ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(checked(creds / "cert.pem"), key)


def unpack(dest: Path):
  raw = BUNDLE.read_bytes()
  check(hashlib.sha256(raw).hexdigest() == DIGEST)
  dest.mkdir(mode=0o700)
  with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
    check(archive.getnames() == list(FILES))
    for member in archive:
      check(member.isfile() and member.size < 1024 * 1024)
      src = archive.extractfile(member)
      if src is None:
        raise ValueError("Incomplete package")
      data = src.read()
      if member.name.endswith(".py"):
        compile(data, member.name, "exec")
      path = dest / member.name
      path.parent.mkdir(mode=0o700, exist_ok=True)
      path.write_bytes(data)
      path.chmod(0o700 if member.name.endswith(".sh") else 0o600)
  (dest / MARKER).touch()
  check(app_version(dest) == VERSION)
  subprocess.run(["bash", "-n", dest / "vehicle/start.sh"], check=True, timeout=5)
  # Import without starting a server, opening a network port or touching Params.
  subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, '.'); import server, vehicle.watch"],
                 cwd=dest, check=True, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def swap(a: Path, b: Path):
  # Linux RENAME_EXCHANGE keeps a complete app at the live path even during power loss.
  libc = ctypes.CDLL(None, use_errno=True)
  if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 2):
    raise OSError(ctypes.get_errno(), "Cannot exchange viewer directories")


def activate(root: Path, new: Path, version: str):
  current = root / "app"
  parked()
  swap(current, new)
  try:
    parked()
    check(app_version(current) == version and os.access(checked(current / "vehicle/start.sh"), os.X_OK))
    check(checked(current / "server.py").stat().st_size > 0)
    sync_directory(root)
  except Exception:
    swap(current, new)
    raise


def sync_directory(path: Path):
  fd = os.open(path, os.O_DIRECTORY)
  try:
    os.fsync(fd)
  finally:
    os.close(fd)


def offer_permits(root: Path):
  # The cabin view and the road recordings with their trips are allowed by default. Once a file exists it holds the owner's choice from the settings screen.
  for name in ("cabin", "history"):
    flag = root / name
    if not os.path.lexists(flag):
      flag.write_text("1")
      flag.chmod(0o600)


def install(action: str, root: Path = ROOT):
  parked()
  if not root.exists():
    if action != "install":
      return
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
      stage = Path(tmp) / "commalive"
      stage.mkdir(mode=0o700)
      (stage / "owner").write_bytes(OWNER)
      (stage / "options").write_text(DEFAULT_OPTIONS)
      offer_permits(stage)
      create_credentials(stage / "credentials", wifi())
      validate_credentials(stage)
      unpack(stage / "app")
      parked()
      stage.rename(root)
    return

  check(checked(checked(root, True) / "owner").read_bytes() == OWNER)
  app, previous = root / "app", root / "previous"
  with open(root / "manage.lock", "a", opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW, 0o600)) as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    parked()
    if not app.exists():
      if action != "install":
        return
      validate_credentials(root)
      check(not (root / "enabled").exists())
      with tempfile.TemporaryDirectory(dir=root) as tmp:
        new = Path(tmp) / "app"
        unpack(new)
        parked()
        if not (root / "options").exists():
          (root / "options").write_text(DEFAULT_OPTIONS)
        offer_permits(root)
        new.rename(app)
      return

    old = app_version(app)
    if action == "rollback":
      check(old == VERSION and app_version(previous) in PREVIOUS_VERSIONS)
      validate_credentials(root)
      (previous / ".hold").touch()
      activate(root, previous, app_version(previous))
      return
    if old == VERSION or (action == "auto" and (app / ".hold").exists()):
      return
    check(old in PREVIOUS_VERSIONS and action in ("auto", "update"))
    validate_credentials(root)
    options = checked(root / "options").read_text().split()
    check(set(options) <= {"--gps", "--nav-route", "--history", "--trip-history"})
    with tempfile.TemporaryDirectory(dir=root) as tmp:
      new = Path(tmp) / "app"
      unpack(new)
      parked()
      backup = Path(tmp) / "old"
      if previous.exists():
        checked(previous, True)
        check(app_version(previous) != "unknown")
        previous.rename(backup)
      try:
        new.rename(previous)
        activate(root, previous, VERSION)
      except Exception:
        # A failed upgrade must not discard the last working rollback target.
        if backup.exists():
          if previous.exists():
            previous.rename(new)
          backup.rename(previous)
        raise
      if old in GPS_OFF_BY_DEFAULT and DEFAULT_OPTIONS not in options:
        staged = Path(tmp) / "options"
        staged.write_text(" ".join([*options, DEFAULT_OPTIONS]))
        staged.chmod(0o600)
        staged.replace(root / "options")
      offer_permits(root)
      sync_directory(root)


if __name__ == "__main__":
  check(os.getuid() != 0 and Path("/AGNOS").is_file())
  os.umask(0o077)
  os.nice(15)
  if sys.argv[1] == "auto":
    time.sleep(2)  # Let manager publish the new offroad state.
  install(sys.argv[1])
