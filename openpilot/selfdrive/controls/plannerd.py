#!/usr/bin/env python3
import time
from dataclasses import asdict

from openpilot.cereal import custom
from opendbc.car.structs import car
from openpilot.common.gps import get_gps_location_service
from openpilot.common.params import Params
from openpilot.common.realtime import Priority, config_realtime_process
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.controls.lib.custin_brake_observer import CustinBrakeObserver, supports_observer
from openpilot.selfdrive.controls.lib.ldw import LaneDepartureWarning
from openpilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlanner
import openpilot.cereal.messaging as messaging


def main():
  config_realtime_process(6, Priority.CTRL_LOW)

  cloudlog.info("plannerd is waiting for CarParams")
  params = Params()
  CP = messaging.log_from_bytes(params.get("CarParams", block=True), car.CarParams)
  cloudlog.info("plannerd got CarParams: %s", CP.brand)

  cloudlog.info("plannerd is waiting for CarParamsSP")
  CP_SP = messaging.log_from_bytes(params.get("CarParamsSP", block=True), custom.CarParamsSP)
  cloudlog.info("plannerd got CarParamsSP")

  gps_location_service = get_gps_location_service(params)
  ignore_services = ["liveMapDataSP", "carStateSP", "selfdriveStateSP", gps_location_service]

  ldw = LaneDepartureWarning()
  longitudinal_planner = LongitudinalPlanner(CP, CP_SP)
  observer = CustinBrakeObserver() if supports_observer(CP) else None
  # Preserve short response events even during an ongoing lead preview.
  last_comparison_ns = {False: 0, True: 0}
  # Controller feedback is optional and must never gate the published plan.
  extra_services = ['carOutput'] if observer is not None else []
  ignore_services.extend(extra_services)
  pm = messaging.PubMaster(['longitudinalPlan', 'driverAssistance', 'longitudinalPlanSP'])
  sm = messaging.SubMaster(['carControl', 'carState', 'controlsState', 'radarState', 'modelV2', 'selfdriveState', 'vehicleParameters',
                            'liveMapDataSP', 'carStateSP', 'selfdriveStateSP', gps_location_service, *extra_services],
                           poll='modelV2', ignore_alive=ignore_services, ignore_avg_freq=ignore_services, ignore_valid=ignore_services)

  while True:
    sm.update()
    longitudinal_planner.sla.update_buttons(sm['selfdriveStateSP'].buttonsReleaseToggle)
    if sm.updated['modelV2']:
      longitudinal_planner.update(sm)
      longitudinal_planner.publish(sm, pm)

      ldw.update(sm.frame, sm['modelV2'], sm['carState'], sm['carControl'])
      msg = messaging.new_message('driverAssistance')
      msg.valid = sm.all_checks()
      msg.driverAssistance.leftLaneDeparture = ldw.left
      msg.driverAssistance.rightLaneDeparture = ldw.right
      pm.send('driverAssistance', msg)

      # Observe only after all three outputs have been sent. No feedback to MPC or actuators.
      if observer is not None:
        try:
          result = observer.update(sm, time.monotonic_ns(), float(longitudinal_planner.output_a_target),
                                   longitudinal_planner.output_should_stop)
          if result is None:
            continue
          compensated = result.response_extra > 0.
          if result.model_ns - last_comparison_ns[compensated] >= 250_000_000:
            cloudlog.event("custinBrakePreview", **asdict(result))
            last_comparison_ns[compensated] = result.model_ns
        except Exception:
          observer = None
          cloudlog.exception("Custin brake diagnostics disabled")


if __name__ == "__main__":
  main()
