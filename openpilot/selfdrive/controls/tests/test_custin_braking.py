import os
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

from opendbc.car.structs import car
from openpilot.cereal import custom, log
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.car.cruise import V_CRUISE_UNSET
from openpilot.selfdrive.controls.lib.custin_braking import CustinBraking, DECEL, MAX_EXTRA, SPEED_KPH
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlanner
from openpilot.selfdrive.controls.tests.test_custin_brake_observer import Inputs, vehicle
from openpilot.sunnypilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlannerSP


def candidate(cp, v50='1', profile='1'):
  with patch.dict(os.environ, CUSTIN_MPC_V50=v50, CUSTIN_BRAKE_PROFILE=profile):
    return CustinBraking(cp)


class TestCustinBraking(OpenpilotTestCase):
  def setUp(self):
    self.enterContext(patch('openpilot.selfdrive.controls.lib.custin_braking.PC', True))
    self.b = candidate(vehicle())
    self.sm = Inputs()
    cs = self.sm['carState']
    cs.canValid, cs.gearShifter, cs.vCruise, cs.vEgo = True, car.CarState.GearShifter.drive, 50., 5.
    self.lead = self.sm['radarState'].leadOne
    self.lead.dRel, self.lead.vLead = 12., 0.
    self.vision = self.sm['modelV2'].leadsV3[0]
    self.vision.x, self.vision.v = [13.52], [0.]

  def run_frames(self, n=15, target=-.6):
    for _ in range(n):
      self.sm.tick()
      output = self.b.apply_profile(self.sm, target, .05)
      self.assertLessEqual(output, target)
      self.assertGreaterEqual(output, target - MAX_EXTRA)
    return output

  def test_default_off(self):
    os.environ.pop('CUSTIN_MPC_V50', None)
    os.environ.pop('CUSTIN_BRAKE_PROFILE', None)
    self.b = CustinBraking(vehicle())
    self.assertFalse(self.b.v50 or self.b.profile)
    self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.)
    self.assertEqual(self.run_frames(), -.6)
    self.assertFalse(candidate(vehicle(), 'true', 'on').active(self.sm))

  def test_vehicle_scope(self):
    for field, value in [('carFingerprint', 'other'), ('openpilotLongitudinalControl', False), ('radarUnavailable', True)]:
      cp = vehicle()
      setattr(cp, field, value)
      self.b = candidate(cp)
      self.assertFalse(self.b.v50 or self.b.profile)

  def test_switches_independent(self):
    self.b = candidate(vehicle(), profile='0')
    self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.5)
    self.assertEqual(self.b.initial_speed(self.sm, 6.), 5.5)
    self.assertEqual(self.run_frames(), -.6)
    self.b = candidate(vehicle(), v50='0')
    self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.)
    self.assertLess(self.run_frames(), -.6)

  def test_solver_only(self):
    p = LongitudinalPlanner.__new__(LongitudinalPlanner)
    p.custin_braking, p.mpc = self.b, MagicMock()
    p.v_desired_filter, p.output_a_target = FirstOrderFilter(4., 2., .05), -1.25
    p._update_mpc(self.sm, 1)
    p.mpc.set_cur_state.assert_called_once_with(4.5, -1.25)
    p.mpc.update.assert_called_once_with(self.sm['modelV2'], self.sm['radarState'], personality=1)
    self.assertEqual(p.v_desired_filter.x, 4.)
    self.assertEqual(p.output_a_target, -1.25)

  def test_solver_failure_resets_profile_until_reconfirmed(self):
    cp = car.CarParams(carFingerprint=str(vehicle().carFingerprint), openpilotLongitudinalControl=True, longitudinalActuatorDelay=.2)
    with patch.dict(os.environ, CUSTIN_BRAKE_PROFILE='1'):
      planner = LongitudinalPlanner(cp, custom.CarParamsSP(), init_v=5.)
    profile = planner.custin_braking
    self.sm['selfdriveState'] = NS(personality=log.LongitudinalPersonality.standard)
    self.sm['vehicleParameters'] = NS(roll=0.)
    self.sm['radarState'].leadTwo = NS(present=False)
    self.lead.aLeadTau = 1.5
    model = self.sm['modelV2']
    model.leadsV3.append(None)
    model.position, model.orientationRate = NS(t=[], x=[]), NS(z=[])
    model.action.shouldStop = False

    def step():
      self.sm.tick()
      planner.update(self.sm)

    # Hold the MPC candidate eligible even if reset zeroes its trajectory.
    with (patch.object(LongitudinalPlannerSP, 'update'),
          patch.object(LongitudinalPlannerSP, 'update_targets', return_value=(15., -.6)),
          patch('openpilot.selfdrive.controls.lib.longitudinal_planner.get_accel_from_plan', return_value=-.6)):
      for _ in range(4):
        step()
      self.assertGreater(profile.extra, 0.)
      solver = MagicMock(wraps=planner.mpc.solver)
      solver.solve.side_effect = [2, 4]
      with (patch.object(planner.mpc, 'solver', solver),
            patch.object(profile, 'apply_profile', wraps=profile.apply_profile) as apply):
        for status in (2, 4):
          step()
          self.assertEqual(planner.mpc.solution_status, status)
          apply.assert_not_called()
          self.assertEqual((profile.samples, profile.extra), (0, 0.))
          self.assertFalse(planner.mpc.x_sol.any())
          self.assertFalse(planner.mpc.u_sol.any())
        self.assertEqual(solver.reset.call_count, 2)
        solver.get.assert_not_called()
      for count in range(1, 4):
        step()
        self.assertEqual(planner.mpc.solution_status, 0)
        self.assertEqual((profile.samples, profile.extra), (count, 0.))
      step()
      self.assertAlmostEqual(profile.extra, .025)

  def test_handoff_to_stock(self):
    for kph, fraction in [(0., 0.), (1., 0.), (2., 0.), (3., .25), (4., .5), (18., .5)]:
      self.sm['carState'].vEgo = kph / 3.6
      for filtered in (.1, 2.):
        expected = filtered + fraction * (kph / 3.6 - filtered)
        self.assertAlmostEqual(self.b.initial_speed(self.sm, filtered), expected)
    self.sm['controlsState'].longControlState = LongCtrlState.stopping
    self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.)

  def test_override_and_bad_state(self):
    for obj, field, value in [
      (self.sm['carControl'], 'longActive', False), (self.sm['carControl'].cruiseControl, 'override', True),
      (self.sm['controlsState'], 'forceDecel', True), (self.sm['controlsState'], 'longControlState', LongCtrlState.off),
      *[(self.sm['carState'], field, value) for field, value in [
        ('gasPressed', True), ('brakePressed', True), ('standstill', True), ('canValid', False),
        ('gearShifter', car.CarState.GearShifter.reverse), ('vCruise', V_CRUISE_UNSET), ('vEgo', float('nan')), ('vEgo', -1.)]]]:
      with self.subTest(field=field), patch.object(obj, field, value):
        self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.)
        self.assertEqual(self.run_frames(), -.6)
    for key in ['carState', 'controlsState', 'carControl', 'radarState', 'modelV2']:
      with patch.dict(self.sm.valid, {key: False}):
        self.assertEqual(self.b.initial_speed(self.sm, 4.), 4.)
        self.assertEqual(self.run_frames(), -.6)

  def test_confirmation_and_bound(self):
    self.assertEqual(self.run_frames(3), -.6)
    self.assertAlmostEqual(self.run_frames(1), -.625)
    self.assertAlmostEqual(self.run_frames(), -.8)
    self.assertEqual(self.run_frames(1, -3.5), -3.5)
    self.assertEqual(self.run_frames(1, .2), .2)
    self.assertEqual(self.b.extra, 0.)
    self.assertEqual(self.run_frames(3), -.6)

  def test_stale_and_changed_track(self):
    self.assertLess(self.run_frames(), -.6)
    self.assertEqual(self.b.apply_profile(self.sm, -.6, .05), -.6)
    self.assertLess(self.run_frames(), -.6)
    self.lead.radarTrackId += 1
    self.assertEqual(self.run_frames(3), -.6)
    self.assertLess(self.run_frames(1), -.6)
    self.sm.now += 200_000_000
    self.assertEqual(self.run_frames(1), -.6)
    self.assertLess(self.run_frames(), -.6)
    self.sm.tick()
    self.sm.logMonoTime['radarState'] -= 100_000_000
    self.assertEqual(self.b.apply_profile(self.sm, -.6, .05), -.6)
    self.assertEqual(self.b.samples, 0)

  def test_reject_bad_lead_or_intervention(self):
    for obj, field, value in [
      (self.vision, 'v', []), (self.vision, 'x', []), (self.vision, 'prob', .3), (self.vision, 'v', [9.]),
      (self.vision, 'x', [100.]), (self.sm['modelV2'].action, 'desiredAcceleration', 0.),
      (self.sm['carState'], 'brakePressed', True), (self.sm['controlsState'], 'longControlState', LongCtrlState.stopping),
      *[(self.lead, field, value) for field, value in [('dRel', float('nan')), ('vLead', 1.5), ('radar', False), ('modelProb', .5),
                                                      ('present', False), ('dRel', 2.5), ('radarTrackId', -1)]]]:
      self.assertLess(self.run_frames(), -.6)
      with self.subTest(field=field), patch.object(obj, field, value):
        self.assertEqual(self.run_frames(1), -.6)
        self.assertEqual(self.b.extra, 0.)
        self.assertEqual(self.b.samples, 0)

  def test_reference_and_geometry_limits(self):
    self.assertEqual(len(SPEED_KPH), len(DECEL))
    self.assertEqual(self.run_frames(target=-1.5), -1.5)
    self.assertAlmostEqual(self.run_frames(target=-1.25), -25./19.)
    self.lead.dRel = 8.
    self.vision.x = [9.52]
    self.assertAlmostEqual(self.run_frames(target=-1.35), -1.453)
    for v in (0., .5, 7., 20.):
      self.sm['carState'].vEgo = v
      self.assertEqual(self.run_frames(), -.6)
