#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void car_update_25(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_24(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_30(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_26(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_27(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_29(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_28(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_31(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_err_fun(double *nom_x, double *delta_x, double *out_7158011948819139051);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_7437941307326595556);
void car_H_mod_fun(double *state, double *out_999010824396535554);
void car_f_fun(double *state, double dt, double *out_1283116412599613923);
void car_F_fun(double *state, double dt, double *out_6760440954329177038);
void car_h_25(double *state, double *unused, double *out_1363985694970783258);
void car_H_25(double *state, double *unused, double *out_5364811301471436023);
void car_h_24(double *state, double *unused, double *out_1551092894635280730);
void car_H_24(double *state, double *unused, double *out_7270547141215338628);
void car_h_30(double *state, double *unused, double *out_6096573069278105067);
void car_H_30(double *state, double *unused, double *out_6165242430746498838);
void car_h_26(double *state, double *unused, double *out_6247651568698252159);
void car_H_26(double *state, double *unused, double *out_6021665365581747927);
void car_h_27(double *state, double *unused, double *out_8286448914472771218);
void car_H_27(double *state, double *unused, double *out_8340005742546923749);
void car_h_29(double *state, double *unused, double *out_9133359120722437752);
void car_H_29(double *state, double *unused, double *out_5655011086432106654);
void car_h_28(double *state, double *unused, double *out_3761253641822931252);
void car_H_28(double *state, double *unused, double *out_7709333970207914388);
void car_h_31(double *state, double *unused, double *out_1521172363321912403);
void car_H_31(double *state, double *unused, double *out_5395457263348396451);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}