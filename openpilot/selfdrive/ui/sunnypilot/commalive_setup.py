"""Offroad setup for both comma displays. Pairing data is shown only on explicit request."""
from concurrent.futures import Future
import time

import raylib_nb as rl
from openpilot.common.qrcode import make_texture
from openpilot.selfdrive.ui.sunnypilot import commalive
from openpilot.selfdrive.ui.ui_state import device
from openpilot.sunnypilot.system.commalive import install
from openpilot.sunnypilot.system.commalive.public_ca import PublicCA
from openpilot.system.ui.lib.application import FontWeight, MousePos, font_fallback, gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget

WHITE = rl.Color(244, 247, 250, 255)
MUTED = rl.Color(179, 198, 212, 255)
BLUE = rl.Color(19, 100, 190, 255)
PANEL = rl.Color(41, 53, 68, 255)
DARK = rl.Color(13, 19, 27, 255)


class SetupDialog(Widget):
  def __init__(self):
    super().__init__()
    self.page = "home"
    self.version = ""
    self.rollback = False
    self.ca: PublicCA | None = None
    self.qr: rl.Texture | None = None
    self.url = ""
    self.deadline = 0.
    self.job: Future[bool] | None = None
    self.buttons: list[tuple[rl.Rectangle, str]] = []
    self.pressed = ""
    self.scale = 1.
    self.x = self.y = 0.

  def _refresh(self):
    root = commalive.ROOT
    self.version = install.app_version(root / "app") if (root / "app").exists() else ""
    self.rollback = self.version == install.VERSION and (root / "previous/vehicle/watch.py").is_file() and not (root / "previous/.custin-0.9.13").exists()

  def show_event(self):
    super().show_event()
    device.set_override_interactive_timeout(180)
    self._go("home")

  def _clear(self):
    if self.ca is not None:
      self.ca.close()
      self.ca = None
    if self.qr is not None:
      rl.unload_texture(self.qr)
      self.qr = None
    self.url = ""
    self.buttons.clear()
    self.pressed = ""

  def hide_event(self):
    self._clear()
    device.set_override_interactive_timeout(None)
    super().hide_event()

  def _go(self, action: str):
    self._clear()
    if action == "close" or not commalive.setup_available():
      self.page = "closed"
      if gui_app.get_active_widget() is self:
        gui_app.pop_widget()
      return
    self.page = action
    try:
      if action == "home":
        self._refresh()
      elif action in ("install", "rollback", "update"):
        if action == "install":
          install.wifi()
        self.job = commalive.start_job(action)
        self.page = "wait"
      elif action == "ca":
        if not (commalive.ROOT / "credentials/CommaLive-CA.crt").is_file():
          self.page = "existing"
          return
        self.ca = PublicCA(commalive.ROOT)
      elif action == "pair":
        self.url = install.pairing_url(commalive.ROOT)
        self.qr = make_texture(self.url)
        self.deadline = time.monotonic() + 90
    except Exception:
      # Never include input values or an exception containing credentials in UI logs.
      self._clear()
      self.page = "error"

  def _update_state(self):
    if not commalive.setup_available() or not device.awake:
      self._go("close")
    elif self.page == "wait" and self.job is not None and self.job.done():
      self._go("done" if self.job.result() else "error")
    elif (self.ca is not None and not self.ca.available()) or (self.qr is not None and time.monotonic() >= self.deadline):
      self._go("home")

  def _rect_at(self, x: float, y: float, w: float, h: float):
    return rl.Rectangle(self.x + x * self.scale, self.y + y * self.scale, w * self.scale, h * self.scale)

  def _text(self, text: str, x: float, y: float, size: int, width: float, color=WHITE):
    font = font_fallback(gui_app.font(FontWeight.MEDIUM))
    scale = min(size * self.scale, width * self.scale * 32 / max(1., measure_text_cached(font, text, 32).x))
    rl.draw_text_ex(font, text, rl.Vector2(self.x + x * self.scale, self.y + y * self.scale), scale, 0, color)

  def _button(self, name: str, label: str, x: float, y: float, width: float, primary=False):
    rect = self._rect_at(x, y, width, 53)
    self.buttons.append((rect, name))
    rl.draw_rectangle_rounded(rect, .38, 8, BLUE if primary else PANEL)
    self._text(label, x + 14, y + 13, 23, width - 27)

  def _hit(self, pos: MousePos) -> str:
    return next((name for rect, name in self.buttons if rl.check_collision_point_rec(rl.Vector2(pos.x, pos.y), rect)), "")

  def _handle_mouse_press(self, mouse_pos: MousePos):
    self.pressed = self._hit(mouse_pos)

  def _handle_mouse_release(self, mouse_pos: MousePos):
    if self.pressed and self.pressed == self._hit(mouse_pos):
      self._go(self.pressed)
    self.pressed = ""

  def _render(self, rect: rl.Rectangle):
    rl.clear_background(DARK)
    if self.page == "closed":
      return
    self.buttons.clear()
    self.scale = min(rect.width / 536, rect.height / 240)
    self.x = rect.x + (rect.width - self.scale * 536) / 2
    self.y = rect.y + (rect.height - self.scale * 240) / 2
    if self.qr is not None:
      qr = self.qr
      scale = max(1, int(208 * self.scale / (qr.width / 10))) / 10
      rl.draw_texture_ex(qr, rl.Vector2(round(self.x + 12 * self.scale), round(self.y + 16 * self.scale)), 0, scale, rl.WHITE)
      self._text(tr("Private pairing URL"), 230, 10, 22, 294)
      self._text(self.url.split("#")[0] + "#", 230, 47, 18, 294, MUTED)
      secret = self.url.split("#")[1]
      for i in range(4):
        self._text((secret[:16], secret[16:33], secret[33:49], secret[49:])[i], 230, 73 + i*23, 19, 285)
      self._button("home", tr("Hide"), 230, 177, 290)
      return
    if self.ca is not None:
      self._text(tr("Download the public CA on the Box"), 16, 8, 22, 500)
      self._text(self.ca.url, 16, 39, 27, 500)
      self._text(tr("Check SHA-256 before trusting"), 16, 82, 19, 510, MUTED)
      for i in range(2):
        self._text(self.ca.fingerprint[32*i:32*(i+1)], 16, 109 + 25*i, 20, 505)
      self._button("home", tr("Back"), 16, 177, 160)
      self._button("pair", tr("Show pairing URL"), 188, 177, 332, True)
      return

    self._text("CommaLive", 16, 12, 29, 240)
    self._text(self.version or install.VERSION, 276, 18, 19, 115, MUTED)
    self._button("close", tr("Close"), 397, 6, 123)
    if self.page == "home" and self.version:
      self._text(tr("On the Box, import the CA before pairing."), 16, 67, 20, 500, MUTED)
      self._button("ca", tr("1. Public CA"), 16, 111, 240, True)
      self._button("pair", tr("2. Pairing URL"), 266, 111, 254, True)
      if self.rollback:
        self._button("confirm", tr("Restore previous version"), 16, 176, 504)
      elif self.version in ("0.9.5", "0.9.12"):
        self._button("update", tr("Update to 0.9.13"), 16, 176, 504)
      else:
        self._text(tr("Enable separately in Device settings."), 16, 190, 20, 500, MUTED)
    elif self.page == "wait":
      self._text(tr("Preparing CommaLive…"), 16, 95, 24, 500)
    else:
      text, detail, target, button = {
        "home": (tr("Connect to private Wi-Fi first."), tr("Creates local keys. Auto-start stays off."), "install", tr("Install")),
        "done": (tr("Ready. Restart after setup."), tr("Check the switch in Device settings."), "home", tr("Continue")),
        "confirm": (tr("Restore the previous service?"), tr("Auto-update will pause. Pairing stays saved."), "rollback", tr("Restore")),
        "existing": (tr("Use the original public CA."), tr("This installation uses an external CA."), "home", tr("Back")),
        "error": (tr("Setup did not finish."), tr("Check Wi-Fi, time and offroad status."), "home", tr("Back")),
      }[self.page]
      self._text(text, 16, 72, 24, 504)
      self._text(detail, 16, 116, 20, 504, MUTED)
      self._button(target, button, 16, 175, 504, True)
