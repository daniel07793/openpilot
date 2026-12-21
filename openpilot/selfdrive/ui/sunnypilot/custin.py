"""Custin braking options shared by both settings layouts."""
from opendbc.car.hyundai.values import CAR
from openpilot.common.params import UnknownKeyName
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.multilang import tr, tr_noop


OPTIONS = (
  ("CustinMpcV50", tr_noop("MPC speed correction"),
   tr_noop("Corrects 20% of the difference between measured speed and the MPC starting speed. Fades out below 4 km/h.")),
  ("CustinBrakeProfile", tr_noop("Personal braking"),
   tr_noop("Uses your recorded braking profile to add gentle braking at 2–24 km/h behind a confirmed stationary vehicle.")),
)


def custin_options():
  # A partial prebuilt update can leave the old native Params registry installed.
  try:
    for key, _, _ in OPTIONS:
      ui_state.params.check_key(key)
  except UnknownKeyName:
    return ()
  return OPTIONS


def is_custin() -> bool:
  return ui_state.CP is not None and ui_state.CP.carFingerprint == CAR.HYUNDAI_CUSTIN_1ST_GEN


def can_edit() -> bool:
  return (ui_state.is_offroad() and not ui_state.engaged and is_custin() and ui_state.has_longitudinal_control
          and ui_state.CP is not None and not ui_state.CP.radarUnavailable)


def disabled_reason() -> str:
  if not ui_state.is_offroad() or ui_state.engaged:
    return tr("Turn the vehicle off to change this setting.")
  if not can_edit():
    return tr("Requires a detected Custin with radar and sunnypilot longitudinal control.")
  return ""


def description(detail: str) -> str:
  return tr(detail) + " " + tr("Experimental. Takes effect next drive. Be ready to brake.")
