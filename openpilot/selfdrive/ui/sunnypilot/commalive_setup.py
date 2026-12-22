"""Setup for both comma displays. Only pairing is offered while parked with the vehicle on. Pairing data is shown only on explicit request."""
from concurrent.futures import Future

import raylib_nb as rl
from openpilot.selfdrive.ui.sunnypilot import commalive
from openpilot.selfdrive.ui.ui_state import device
from openpilot.sunnypilot.system.commalive import install
from openpilot.sunnypilot.system.commalive.pairing import Pairing
from openpilot.system.ui.lib.application import FontWeight, MousePos, font_fallback, gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget

WHITE = rl.Color(244, 247, 250, 255)
MUTED = rl.Color(179, 198, 212, 255)
BLUE = rl.Color(19, 100, 190, 255)
PANEL = rl.Color(41, 53, 68, 255)
DARK = rl.Color(13, 19, 27, 255)
MAINTENANCE = ("install", "update", "rollback", "confirm", "wait")  # offroad only


def allowed(page: str) -> bool:
  return commalive.setup_available() if page in MAINTENANCE else commalive.pairing_available()


class SetupDialog(Widget):
  def __init__(self):
    super().__init__()
    self.page = "home"
    self.version = ""
    self.rollback = False
    self.pairing: Pairing | None = None
    self.job: Future[bool] | None = None
    self.buttons: list[tuple[rl.Rectangle, str]] = []
    self.pressed = ""
    self.scale = 1.
    self.x = self.y = 0.

  def _refresh(self):
    root = commalive.ROOT
    self.version = install.app_version(root / "app") if (root / "app").exists() else ""
    self.rollback = (self.version == install.VERSION and (root / "previous/vehicle/watch.py").is_file()
                     and install.app_version(root / "previous") in install.PREVIOUS_VERSIONS)

  def show_event(self):
    super().show_event()
    device.set_override_interactive_timeout(180)
    self._go("home")

  def _clear(self):
    if self.pairing is not None:
      self.pairing.close()
      self.pairing = None
    self.buttons.clear()
    self.pressed = ""

  def hide_event(self):
    self._clear()
    device.set_override_interactive_timeout(None)
    super().hide_event()

  def _go(self, action: str):
    self._clear()
    if action == "close" or not allowed(action):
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
      elif action == "pair":
        self.pairing = Pairing(commalive.ROOT, commalive.pairing_available)
        device.set_override_interactive_timeout(180)
    except Exception:
      # Never include input values or an exception containing credentials in UI logs.
      self._clear()
      self.page = "error"

  def _update_state(self):
    if not allowed(self.page) or not device.awake:
      self._go("close")
    elif self.page == "wait" and self.job is not None and self.job.done():
      self._go("done" if self.job.result() else "error")
    elif self.pairing is not None:
      result = self.pairing.poll()
      if result is not None:
        self._go(result)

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
    if self.pairing is not None:
      if self.pairing.code:
        self._text(tr("Enter this code on the AI Box"), 18, 14, 25, 382)
        seconds = self.pairing.seconds()
        self._text(f"{seconds // 60:02}:{seconds % 60:02}", 440, 14, 25, 80, rl.Color(87, 224, 198, 255))
        # Measure one digit at a time so the full code never enters the shared text cache.
        for i, digit in enumerate(self.pairing.code):
          x = 18 + i * 82 + (16 if i >= 3 else 0)
          rl.draw_rectangle_rounded(self._rect_at(x, 59, 74, 91), .28, 8, PANEL)
          self._text(digit, x + 16, 67, 70, 48)
        self._text(tr("Use the same Wi-Fi network"), 18, 187, 21, 307, MUTED)
      else:
        self._text(tr("Preparing CommaLive…"), 16, 95, 24, 500)
      self._button("home", tr("Cancel pairing"), 338, 172, 180)
      return

    self._text("CommaLive", 16, 12, 29, 240)
    self._text(self.version or install.VERSION, 276, 18, 19, 115, MUTED)
    self._button("close", tr("Close"), 397, 6, 123)
    maintenance = commalive.setup_available()
    if self.page == "home" and not maintenance and self.version != install.VERSION:
      self._text(tr("Turn the vehicle off to install or update."), 16, 85, 21, 504, MUTED)
    elif self.page == "home" and self.version:
      if self.version == install.VERSION:
        self._text(tr("Connect the AI Box to the same Wi-Fi."), 16, 65, 21, 504, MUTED)
        self._button("pair", tr("Show pairing code"), 16, 105, 504, True)
        if not maintenance:
          self._text(tr("Keep the vehicle in Park until pairing is done."), 16, 190, 20, 500, MUTED)
        elif self.rollback:
          self._button("confirm", tr("Restore previous version"), 16, 173, 504)
        else:
          self._text(tr("Enable separately in Device settings."), 16, 190, 20, 500, MUTED)
      elif self.version in install.PREVIOUS_VERSIONS:
        self._text(tr("Update CommaLive to pair a new AI Box."), 16, 85, 21, 504, MUTED)
        self._button("update", tr("Update to {}").format(install.VERSION), 16, 175, 504, True)
      else:
        self._text(tr("Unsupported CommaLive version."), 16, 95, 24, 500)
    elif self.page == "wait":
      self._text(tr("Preparing CommaLive…"), 16, 95, 24, 500)
    else:
      text, detail, target, button = {
        "home": (tr("Connect to private Wi-Fi first."), tr("Creates local keys. Auto-start stays off."), "install", tr("Install")),
        "done": (tr("Ready. Restart after setup."), tr("Check the switch in Device settings."), "home", tr("Continue")),
        "confirm": (tr("Restore the previous service?"), tr("Auto-update will pause. Pairing stays saved."), "rollback", tr("Restore")),
        "paired": (tr("AI Box paired"), tr("Check the switch in Device settings."), "close", tr("Close")),
        "expired": (tr("Pairing code expired."), tr("Request a new code."), "pair", tr("Show pairing code")),
        "locked": (tr("Three attempts failed."), tr("This code is no longer valid."), "home", tr("Back")),
        "wifi": (tr("Wi-Fi unavailable."), tr("Connect the AI Box to the same Wi-Fi."), "home", tr("Back")),
        "parked": (tr("Setup did not finish."), tr("Keep the vehicle in Park until pairing is done."), "home", tr("Back")),
        "busy": (tr("CommaLive is busy."), tr("Try again later."), "home", tr("Back")),
        "credentials": (tr("Check the vehicle certificate."), tr("Pairing failed."), "home", tr("Back")),
        "error": (tr("Setup did not finish."), tr("Check Wi-Fi and time. Keep the vehicle parked."), "home", tr("Back")),
      }[self.page]
      self._text(text, 16, 72, 24, 504)
      self._text(detail, 16, 116, 20, 504, MUTED)
      self._button(target, button, 16, 175, 504, True)
