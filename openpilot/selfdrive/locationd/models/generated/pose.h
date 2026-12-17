#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_1810409068867023721);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_6036713256194198202);
void pose_H_mod_fun(double *state, double *out_270915212569068594);
void pose_f_fun(double *state, double dt, double *out_413581370094622504);
void pose_F_fun(double *state, double dt, double *out_7938226956843590259);
void pose_h_4(double *state, double *unused, double *out_9049170355623040119);
void pose_H_4(double *state, double *unused, double *out_2881001328160682841);
void pose_h_10(double *state, double *unused, double *out_2180383579900466147);
void pose_H_10(double *state, double *unused, double *out_2345382719370593258);
void pose_h_13(double *state, double *unused, double *out_8844227629481509733);
void pose_H_13(double *state, double *unused, double *out_331272497171649960);
void pose_h_14(double *state, double *unused, double *out_7899747560007053365);
void pose_H_14(double *state, double *unused, double *out_5963789760456055137);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}