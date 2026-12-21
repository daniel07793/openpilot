"""Build the offline vehicle.sh payload from a verified CommaLive release tree."""
import io
import sys
import tarfile
import gzip
from pathlib import Path

FILES = (
  "vehicle/pair.py", "vehicle/_pysrp.py",
  "vehicle/start.sh", "vehicle/watch.py", "vehicle/manage.py", "server.py", "archive.py", "journeys.py", "telemetry.py", "avc.py", "cabin.py",
  "web/cockpit.js", "web/cockpit.css", "web/index.html", "web/icon.svg", "web/app.js", "web/style.css", "web/devices.js", "web/sw.js",
  "web/manifest.webmanifest", "web/icon-180.png", "web/icon-192.png", "web/icon-512.png",
)
VERSION = "0.9.14"
MARKER = f".custin-{VERSION}"
BUNDLE = Path(__file__).with_name(f"vehicle-{VERSION}.tar.gz")


def package(source: Path) -> bytes:
  data = io.BytesIO()
  with tarfile.open(fileobj=data, mode="w") as tar:
    for name in FILES:
      item = tarfile.TarInfo(name)
      item.mode = 0o700 if name.endswith(".sh") else 0o600
      content = (source / name).read_bytes()
      item.size = len(content)
      tar.addfile(item, io.BytesIO(content))
  return gzip.compress(data.getvalue(), mtime=0)


if __name__ == "__main__":
  BUNDLE.write_bytes(package(Path(sys.argv[1])))
