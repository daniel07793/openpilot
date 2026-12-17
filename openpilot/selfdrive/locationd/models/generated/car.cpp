#include "car.h"

namespace {
#define DIM 9
#define EDIM 9
#define MEDIM 9
typedef void (*Hfun)(double *, double *, double *);

double rotational_inertia;

void set_rotational_inertia(double x){ rotational_inertia = x;}

double center_to_front;

void set_center_to_front(double x){ center_to_front = x;}

double center_to_rear;

void set_center_to_rear(double x){ center_to_rear = x;}

double stiffness_front;

void set_stiffness_front(double x){ stiffness_front = x;}

double stiffness_rear;

void set_stiffness_rear(double x){ stiffness_rear = x;}
const static double MAHA_THRESH_25 = 3.8414588206941227;
const static double MAHA_THRESH_24 = 5.991464547107981;
const static double MAHA_THRESH_30 = 3.8414588206941227;
const static double MAHA_THRESH_26 = 3.8414588206941227;
const static double MAHA_THRESH_27 = 3.8414588206941227;
const static double MAHA_THRESH_29 = 3.8414588206941227;
const static double MAHA_THRESH_28 = 3.8414588206941227;
const static double MAHA_THRESH_31 = 3.8414588206941227;

/******************************************************************************
 *                      Code generated with SymPy 1.14.0                      *
 *                                                                            *
 *              See http://www.sympy.org/ for more information.               *
 *                                                                            *
 *                         This file is part of 'ekf'                         *
 ******************************************************************************/
void err_fun(double *nom_x, double *delta_x, double *out_7158011948819139051) {
   out_7158011948819139051[0] = delta_x[0] + nom_x[0];
   out_7158011948819139051[1] = delta_x[1] + nom_x[1];
   out_7158011948819139051[2] = delta_x[2] + nom_x[2];
   out_7158011948819139051[3] = delta_x[3] + nom_x[3];
   out_7158011948819139051[4] = delta_x[4] + nom_x[4];
   out_7158011948819139051[5] = delta_x[5] + nom_x[5];
   out_7158011948819139051[6] = delta_x[6] + nom_x[6];
   out_7158011948819139051[7] = delta_x[7] + nom_x[7];
   out_7158011948819139051[8] = delta_x[8] + nom_x[8];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_7437941307326595556) {
   out_7437941307326595556[0] = -nom_x[0] + true_x[0];
   out_7437941307326595556[1] = -nom_x[1] + true_x[1];
   out_7437941307326595556[2] = -nom_x[2] + true_x[2];
   out_7437941307326595556[3] = -nom_x[3] + true_x[3];
   out_7437941307326595556[4] = -nom_x[4] + true_x[4];
   out_7437941307326595556[5] = -nom_x[5] + true_x[5];
   out_7437941307326595556[6] = -nom_x[6] + true_x[6];
   out_7437941307326595556[7] = -nom_x[7] + true_x[7];
   out_7437941307326595556[8] = -nom_x[8] + true_x[8];
}
void H_mod_fun(double *state, double *out_999010824396535554) {
   out_999010824396535554[0] = 1.0;
   out_999010824396535554[1] = 0.0;
   out_999010824396535554[2] = 0.0;
   out_999010824396535554[3] = 0.0;
   out_999010824396535554[4] = 0.0;
   out_999010824396535554[5] = 0.0;
   out_999010824396535554[6] = 0.0;
   out_999010824396535554[7] = 0.0;
   out_999010824396535554[8] = 0.0;
   out_999010824396535554[9] = 0.0;
   out_999010824396535554[10] = 1.0;
   out_999010824396535554[11] = 0.0;
   out_999010824396535554[12] = 0.0;
   out_999010824396535554[13] = 0.0;
   out_999010824396535554[14] = 0.0;
   out_999010824396535554[15] = 0.0;
   out_999010824396535554[16] = 0.0;
   out_999010824396535554[17] = 0.0;
   out_999010824396535554[18] = 0.0;
   out_999010824396535554[19] = 0.0;
   out_999010824396535554[20] = 1.0;
   out_999010824396535554[21] = 0.0;
   out_999010824396535554[22] = 0.0;
   out_999010824396535554[23] = 0.0;
   out_999010824396535554[24] = 0.0;
   out_999010824396535554[25] = 0.0;
   out_999010824396535554[26] = 0.0;
   out_999010824396535554[27] = 0.0;
   out_999010824396535554[28] = 0.0;
   out_999010824396535554[29] = 0.0;
   out_999010824396535554[30] = 1.0;
   out_999010824396535554[31] = 0.0;
   out_999010824396535554[32] = 0.0;
   out_999010824396535554[33] = 0.0;
   out_999010824396535554[34] = 0.0;
   out_999010824396535554[35] = 0.0;
   out_999010824396535554[36] = 0.0;
   out_999010824396535554[37] = 0.0;
   out_999010824396535554[38] = 0.0;
   out_999010824396535554[39] = 0.0;
   out_999010824396535554[40] = 1.0;
   out_999010824396535554[41] = 0.0;
   out_999010824396535554[42] = 0.0;
   out_999010824396535554[43] = 0.0;
   out_999010824396535554[44] = 0.0;
   out_999010824396535554[45] = 0.0;
   out_999010824396535554[46] = 0.0;
   out_999010824396535554[47] = 0.0;
   out_999010824396535554[48] = 0.0;
   out_999010824396535554[49] = 0.0;
   out_999010824396535554[50] = 1.0;
   out_999010824396535554[51] = 0.0;
   out_999010824396535554[52] = 0.0;
   out_999010824396535554[53] = 0.0;
   out_999010824396535554[54] = 0.0;
   out_999010824396535554[55] = 0.0;
   out_999010824396535554[56] = 0.0;
   out_999010824396535554[57] = 0.0;
   out_999010824396535554[58] = 0.0;
   out_999010824396535554[59] = 0.0;
   out_999010824396535554[60] = 1.0;
   out_999010824396535554[61] = 0.0;
   out_999010824396535554[62] = 0.0;
   out_999010824396535554[63] = 0.0;
   out_999010824396535554[64] = 0.0;
   out_999010824396535554[65] = 0.0;
   out_999010824396535554[66] = 0.0;
   out_999010824396535554[67] = 0.0;
   out_999010824396535554[68] = 0.0;
   out_999010824396535554[69] = 0.0;
   out_999010824396535554[70] = 1.0;
   out_999010824396535554[71] = 0.0;
   out_999010824396535554[72] = 0.0;
   out_999010824396535554[73] = 0.0;
   out_999010824396535554[74] = 0.0;
   out_999010824396535554[75] = 0.0;
   out_999010824396535554[76] = 0.0;
   out_999010824396535554[77] = 0.0;
   out_999010824396535554[78] = 0.0;
   out_999010824396535554[79] = 0.0;
   out_999010824396535554[80] = 1.0;
}
void f_fun(double *state, double dt, double *out_1283116412599613923) {
   out_1283116412599613923[0] = state[0];
   out_1283116412599613923[1] = state[1];
   out_1283116412599613923[2] = state[2];
   out_1283116412599613923[3] = state[3];
   out_1283116412599613923[4] = state[4];
   out_1283116412599613923[5] = dt*(stiffness_front*(-state[2] - state[3] + state[7])*state[0]/state[1] + (-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/state[4] + ((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4])*state[6] - 9.8100000000000005*state[8]) + state[5];
   out_1283116412599613923[6] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*state[4])) + state[6];
   out_1283116412599613923[7] = state[7];
   out_1283116412599613923[8] = state[8];
}
void F_fun(double *state, double dt, double *out_6760440954329177038) {
   out_6760440954329177038[0] = 1;
   out_6760440954329177038[1] = 0;
   out_6760440954329177038[2] = 0;
   out_6760440954329177038[3] = 0;
   out_6760440954329177038[4] = 0;
   out_6760440954329177038[5] = 0;
   out_6760440954329177038[6] = 0;
   out_6760440954329177038[7] = 0;
   out_6760440954329177038[8] = 0;
   out_6760440954329177038[9] = 0;
   out_6760440954329177038[10] = 1;
   out_6760440954329177038[11] = 0;
   out_6760440954329177038[12] = 0;
   out_6760440954329177038[13] = 0;
   out_6760440954329177038[14] = 0;
   out_6760440954329177038[15] = 0;
   out_6760440954329177038[16] = 0;
   out_6760440954329177038[17] = 0;
   out_6760440954329177038[18] = 0;
   out_6760440954329177038[19] = 0;
   out_6760440954329177038[20] = 1;
   out_6760440954329177038[21] = 0;
   out_6760440954329177038[22] = 0;
   out_6760440954329177038[23] = 0;
   out_6760440954329177038[24] = 0;
   out_6760440954329177038[25] = 0;
   out_6760440954329177038[26] = 0;
   out_6760440954329177038[27] = 0;
   out_6760440954329177038[28] = 0;
   out_6760440954329177038[29] = 0;
   out_6760440954329177038[30] = 1;
   out_6760440954329177038[31] = 0;
   out_6760440954329177038[32] = 0;
   out_6760440954329177038[33] = 0;
   out_6760440954329177038[34] = 0;
   out_6760440954329177038[35] = 0;
   out_6760440954329177038[36] = 0;
   out_6760440954329177038[37] = 0;
   out_6760440954329177038[38] = 0;
   out_6760440954329177038[39] = 0;
   out_6760440954329177038[40] = 1;
   out_6760440954329177038[41] = 0;
   out_6760440954329177038[42] = 0;
   out_6760440954329177038[43] = 0;
   out_6760440954329177038[44] = 0;
   out_6760440954329177038[45] = dt*(stiffness_front*(-state[2] - state[3] + state[7])/state[1] + (-stiffness_front - stiffness_rear)*state[5]/state[4] + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[6]/state[4]);
   out_6760440954329177038[46] = -dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/pow(state[1], 2);
   out_6760440954329177038[47] = -dt*stiffness_front*state[0]/state[1];
   out_6760440954329177038[48] = -dt*stiffness_front*state[0]/state[1];
   out_6760440954329177038[49] = dt*(-(-stiffness_front*state[0] - stiffness_rear*state[0])*state[5]/pow(state[4], 2) + (-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/pow(state[4], 2) - 1)*state[6]);
   out_6760440954329177038[50] = dt*(-stiffness_front*state[0] - stiffness_rear*state[0])/state[4] + 1;
   out_6760440954329177038[51] = dt*((-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/state[4] - state[4]);
   out_6760440954329177038[52] = dt*stiffness_front*state[0]/state[1];
   out_6760440954329177038[53] = -9.8100000000000005*dt;
   out_6760440954329177038[54] = dt*(center_to_front*stiffness_front*(-state[2] - state[3] + state[7])/(rotational_inertia*state[1]) + (-center_to_front*stiffness_front + center_to_rear*stiffness_rear)*state[5]/(rotational_inertia*state[4]) + (-pow(center_to_front, 2)*stiffness_front - pow(center_to_rear, 2)*stiffness_rear)*state[6]/(rotational_inertia*state[4]));
   out_6760440954329177038[55] = -center_to_front*dt*stiffness_front*(-state[2] - state[3] + state[7])*state[0]/(rotational_inertia*pow(state[1], 2));
   out_6760440954329177038[56] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_6760440954329177038[57] = -center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_6760440954329177038[58] = dt*(-(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])*state[5]/(rotational_inertia*pow(state[4], 2)) - (-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])*state[6]/(rotational_inertia*pow(state[4], 2)));
   out_6760440954329177038[59] = dt*(-center_to_front*stiffness_front*state[0] + center_to_rear*stiffness_rear*state[0])/(rotational_inertia*state[4]);
   out_6760440954329177038[60] = dt*(-pow(center_to_front, 2)*stiffness_front*state[0] - pow(center_to_rear, 2)*stiffness_rear*state[0])/(rotational_inertia*state[4]) + 1;
   out_6760440954329177038[61] = center_to_front*dt*stiffness_front*state[0]/(rotational_inertia*state[1]);
   out_6760440954329177038[62] = 0;
   out_6760440954329177038[63] = 0;
   out_6760440954329177038[64] = 0;
   out_6760440954329177038[65] = 0;
   out_6760440954329177038[66] = 0;
   out_6760440954329177038[67] = 0;
   out_6760440954329177038[68] = 0;
   out_6760440954329177038[69] = 0;
   out_6760440954329177038[70] = 1;
   out_6760440954329177038[71] = 0;
   out_6760440954329177038[72] = 0;
   out_6760440954329177038[73] = 0;
   out_6760440954329177038[74] = 0;
   out_6760440954329177038[75] = 0;
   out_6760440954329177038[76] = 0;
   out_6760440954329177038[77] = 0;
   out_6760440954329177038[78] = 0;
   out_6760440954329177038[79] = 0;
   out_6760440954329177038[80] = 1;
}
void h_25(double *state, double *unused, double *out_1363985694970783258) {
   out_1363985694970783258[0] = state[6];
}
void H_25(double *state, double *unused, double *out_5364811301471436023) {
   out_5364811301471436023[0] = 0;
   out_5364811301471436023[1] = 0;
   out_5364811301471436023[2] = 0;
   out_5364811301471436023[3] = 0;
   out_5364811301471436023[4] = 0;
   out_5364811301471436023[5] = 0;
   out_5364811301471436023[6] = 1;
   out_5364811301471436023[7] = 0;
   out_5364811301471436023[8] = 0;
}
void h_24(double *state, double *unused, double *out_1551092894635280730) {
   out_1551092894635280730[0] = state[4];
   out_1551092894635280730[1] = state[5];
}
void H_24(double *state, double *unused, double *out_7270547141215338628) {
   out_7270547141215338628[0] = 0;
   out_7270547141215338628[1] = 0;
   out_7270547141215338628[2] = 0;
   out_7270547141215338628[3] = 0;
   out_7270547141215338628[4] = 1;
   out_7270547141215338628[5] = 0;
   out_7270547141215338628[6] = 0;
   out_7270547141215338628[7] = 0;
   out_7270547141215338628[8] = 0;
   out_7270547141215338628[9] = 0;
   out_7270547141215338628[10] = 0;
   out_7270547141215338628[11] = 0;
   out_7270547141215338628[12] = 0;
   out_7270547141215338628[13] = 0;
   out_7270547141215338628[14] = 1;
   out_7270547141215338628[15] = 0;
   out_7270547141215338628[16] = 0;
   out_7270547141215338628[17] = 0;
}
void h_30(double *state, double *unused, double *out_6096573069278105067) {
   out_6096573069278105067[0] = state[4];
}
void H_30(double *state, double *unused, double *out_6165242430746498838) {
   out_6165242430746498838[0] = 0;
   out_6165242430746498838[1] = 0;
   out_6165242430746498838[2] = 0;
   out_6165242430746498838[3] = 0;
   out_6165242430746498838[4] = 1;
   out_6165242430746498838[5] = 0;
   out_6165242430746498838[6] = 0;
   out_6165242430746498838[7] = 0;
   out_6165242430746498838[8] = 0;
}
void h_26(double *state, double *unused, double *out_6247651568698252159) {
   out_6247651568698252159[0] = state[7];
}
void H_26(double *state, double *unused, double *out_6021665365581747927) {
   out_6021665365581747927[0] = 0;
   out_6021665365581747927[1] = 0;
   out_6021665365581747927[2] = 0;
   out_6021665365581747927[3] = 0;
   out_6021665365581747927[4] = 0;
   out_6021665365581747927[5] = 0;
   out_6021665365581747927[6] = 0;
   out_6021665365581747927[7] = 1;
   out_6021665365581747927[8] = 0;
}
void h_27(double *state, double *unused, double *out_8286448914472771218) {
   out_8286448914472771218[0] = state[3];
}
void H_27(double *state, double *unused, double *out_8340005742546923749) {
   out_8340005742546923749[0] = 0;
   out_8340005742546923749[1] = 0;
   out_8340005742546923749[2] = 0;
   out_8340005742546923749[3] = 1;
   out_8340005742546923749[4] = 0;
   out_8340005742546923749[5] = 0;
   out_8340005742546923749[6] = 0;
   out_8340005742546923749[7] = 0;
   out_8340005742546923749[8] = 0;
}
void h_29(double *state, double *unused, double *out_9133359120722437752) {
   out_9133359120722437752[0] = state[1];
}
void H_29(double *state, double *unused, double *out_5655011086432106654) {
   out_5655011086432106654[0] = 0;
   out_5655011086432106654[1] = 1;
   out_5655011086432106654[2] = 0;
   out_5655011086432106654[3] = 0;
   out_5655011086432106654[4] = 0;
   out_5655011086432106654[5] = 0;
   out_5655011086432106654[6] = 0;
   out_5655011086432106654[7] = 0;
   out_5655011086432106654[8] = 0;
}
void h_28(double *state, double *unused, double *out_3761253641822931252) {
   out_3761253641822931252[0] = state[0];
}
void H_28(double *state, double *unused, double *out_7709333970207914388) {
   out_7709333970207914388[0] = 1;
   out_7709333970207914388[1] = 0;
   out_7709333970207914388[2] = 0;
   out_7709333970207914388[3] = 0;
   out_7709333970207914388[4] = 0;
   out_7709333970207914388[5] = 0;
   out_7709333970207914388[6] = 0;
   out_7709333970207914388[7] = 0;
   out_7709333970207914388[8] = 0;
}
void h_31(double *state, double *unused, double *out_1521172363321912403) {
   out_1521172363321912403[0] = state[8];
}
void H_31(double *state, double *unused, double *out_5395457263348396451) {
   out_5395457263348396451[0] = 0;
   out_5395457263348396451[1] = 0;
   out_5395457263348396451[2] = 0;
   out_5395457263348396451[3] = 0;
   out_5395457263348396451[4] = 0;
   out_5395457263348396451[5] = 0;
   out_5395457263348396451[6] = 0;
   out_5395457263348396451[7] = 0;
   out_5395457263348396451[8] = 1;
}
#include <eigen3/Eigen/Dense>
#include <iostream>

typedef Eigen::Matrix<double, DIM, DIM, Eigen::RowMajor> DDM;
typedef Eigen::Matrix<double, EDIM, EDIM, Eigen::RowMajor> EEM;
typedef Eigen::Matrix<double, DIM, EDIM, Eigen::RowMajor> DEM;

void predict(double *in_x, double *in_P, double *in_Q, double dt) {
  typedef Eigen::Matrix<double, MEDIM, MEDIM, Eigen::RowMajor> RRM;

  double nx[DIM] = {0};
  double in_F[EDIM*EDIM] = {0};

  // functions from sympy
  f_fun(in_x, dt, nx);
  F_fun(in_x, dt, in_F);


  EEM F(in_F);
  EEM P(in_P);
  EEM Q(in_Q);

  RRM F_main = F.topLeftCorner(MEDIM, MEDIM);
  P.topLeftCorner(MEDIM, MEDIM) = (F_main * P.topLeftCorner(MEDIM, MEDIM)) * F_main.transpose();
  P.topRightCorner(MEDIM, EDIM - MEDIM) = F_main * P.topRightCorner(MEDIM, EDIM - MEDIM);
  P.bottomLeftCorner(EDIM - MEDIM, MEDIM) = P.bottomLeftCorner(EDIM - MEDIM, MEDIM) * F_main.transpose();

  P = P + dt*Q;

  // copy out state
  memcpy(in_x, nx, DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
}

// note: extra_args dim only correct when null space projecting
// otherwise 1
template <int ZDIM, int EADIM, bool MAHA_TEST>
void update(double *in_x, double *in_P, Hfun h_fun, Hfun H_fun, Hfun Hea_fun, double *in_z, double *in_R, double *in_ea, double MAHA_THRESHOLD) {
  typedef Eigen::Matrix<double, ZDIM, ZDIM, Eigen::RowMajor> ZZM;
  typedef Eigen::Matrix<double, ZDIM, DIM, Eigen::RowMajor> ZDM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, EDIM, Eigen::RowMajor> XEM;
  //typedef Eigen::Matrix<double, EDIM, ZDIM, Eigen::RowMajor> EZM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, 1> X1M;
  typedef Eigen::Matrix<double, Eigen::Dynamic, Eigen::Dynamic, Eigen::RowMajor> XXM;

  double in_hx[ZDIM] = {0};
  double in_H[ZDIM * DIM] = {0};
  double in_H_mod[EDIM * DIM] = {0};
  double delta_x[EDIM] = {0};
  double x_new[DIM] = {0};


  // state x, P
  Eigen::Matrix<double, ZDIM, 1> z(in_z);
  EEM P(in_P);
  ZZM pre_R(in_R);

  // functions from sympy
  h_fun(in_x, in_ea, in_hx);
  H_fun(in_x, in_ea, in_H);
  ZDM pre_H(in_H);

  // get y (y = z - hx)
  Eigen::Matrix<double, ZDIM, 1> pre_y(in_hx); pre_y = z - pre_y;
  X1M y; XXM H; XXM R;
  if (Hea_fun){
    typedef Eigen::Matrix<double, ZDIM, EADIM, Eigen::RowMajor> ZAM;
    double in_Hea[ZDIM * EADIM] = {0};
    Hea_fun(in_x, in_ea, in_Hea);
    ZAM Hea(in_Hea);
    XXM A = Hea.transpose().fullPivLu().kernel();


    y = A.transpose() * pre_y;
    H = A.transpose() * pre_H;
    R = A.transpose() * pre_R * A;
  } else {
    y = pre_y;
    H = pre_H;
    R = pre_R;
  }
  // get modified H
  H_mod_fun(in_x, in_H_mod);
  DEM H_mod(in_H_mod);
  XEM H_err = H * H_mod;

  // Do mahalobis distance test
  if (MAHA_TEST){
    XXM a = (H_err * P * H_err.transpose() + R).inverse();
    double maha_dist = y.transpose() * a * y;
    if (maha_dist > MAHA_THRESHOLD){
      R = 1.0e16 * R;
    }
  }

  // Outlier resilient weighting
  double weight = 1;//(1.5)/(1 + y.squaredNorm()/R.sum());

  // kalman gains and I_KH
  XXM S = ((H_err * P) * H_err.transpose()) + R/weight;
  XEM KT = S.fullPivLu().solve(H_err * P.transpose());
  //EZM K = KT.transpose(); TODO: WHY DOES THIS NOT COMPILE?
  //EZM K = S.fullPivLu().solve(H_err * P.transpose()).transpose();
  //std::cout << "Here is the matrix rot:\n" << K << std::endl;
  EEM I_KH = Eigen::Matrix<double, EDIM, EDIM>::Identity() - (KT.transpose() * H_err);

  // update state by injecting dx
  Eigen::Matrix<double, EDIM, 1> dx(delta_x);
  dx  = (KT.transpose() * y);
  memcpy(delta_x, dx.data(), EDIM * sizeof(double));
  err_fun(in_x, delta_x, x_new);
  Eigen::Matrix<double, DIM, 1> x(x_new);

  // update cov
  P = ((I_KH * P) * I_KH.transpose()) + ((KT.transpose() * R) * KT);

  // copy out state
  memcpy(in_x, x.data(), DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
  memcpy(in_z, y.data(), y.rows() * sizeof(double));
}




}
extern "C" {

void car_update_25(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_25, H_25, NULL, in_z, in_R, in_ea, MAHA_THRESH_25);
}
void car_update_24(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<2, 3, 0>(in_x, in_P, h_24, H_24, NULL, in_z, in_R, in_ea, MAHA_THRESH_24);
}
void car_update_30(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_30, H_30, NULL, in_z, in_R, in_ea, MAHA_THRESH_30);
}
void car_update_26(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_26, H_26, NULL, in_z, in_R, in_ea, MAHA_THRESH_26);
}
void car_update_27(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_27, H_27, NULL, in_z, in_R, in_ea, MAHA_THRESH_27);
}
void car_update_29(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_29, H_29, NULL, in_z, in_R, in_ea, MAHA_THRESH_29);
}
void car_update_28(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_28, H_28, NULL, in_z, in_R, in_ea, MAHA_THRESH_28);
}
void car_update_31(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<1, 3, 0>(in_x, in_P, h_31, H_31, NULL, in_z, in_R, in_ea, MAHA_THRESH_31);
}
void car_err_fun(double *nom_x, double *delta_x, double *out_7158011948819139051) {
  err_fun(nom_x, delta_x, out_7158011948819139051);
}
void car_inv_err_fun(double *nom_x, double *true_x, double *out_7437941307326595556) {
  inv_err_fun(nom_x, true_x, out_7437941307326595556);
}
void car_H_mod_fun(double *state, double *out_999010824396535554) {
  H_mod_fun(state, out_999010824396535554);
}
void car_f_fun(double *state, double dt, double *out_1283116412599613923) {
  f_fun(state,  dt, out_1283116412599613923);
}
void car_F_fun(double *state, double dt, double *out_6760440954329177038) {
  F_fun(state,  dt, out_6760440954329177038);
}
void car_h_25(double *state, double *unused, double *out_1363985694970783258) {
  h_25(state, unused, out_1363985694970783258);
}
void car_H_25(double *state, double *unused, double *out_5364811301471436023) {
  H_25(state, unused, out_5364811301471436023);
}
void car_h_24(double *state, double *unused, double *out_1551092894635280730) {
  h_24(state, unused, out_1551092894635280730);
}
void car_H_24(double *state, double *unused, double *out_7270547141215338628) {
  H_24(state, unused, out_7270547141215338628);
}
void car_h_30(double *state, double *unused, double *out_6096573069278105067) {
  h_30(state, unused, out_6096573069278105067);
}
void car_H_30(double *state, double *unused, double *out_6165242430746498838) {
  H_30(state, unused, out_6165242430746498838);
}
void car_h_26(double *state, double *unused, double *out_6247651568698252159) {
  h_26(state, unused, out_6247651568698252159);
}
void car_H_26(double *state, double *unused, double *out_6021665365581747927) {
  H_26(state, unused, out_6021665365581747927);
}
void car_h_27(double *state, double *unused, double *out_8286448914472771218) {
  h_27(state, unused, out_8286448914472771218);
}
void car_H_27(double *state, double *unused, double *out_8340005742546923749) {
  H_27(state, unused, out_8340005742546923749);
}
void car_h_29(double *state, double *unused, double *out_9133359120722437752) {
  h_29(state, unused, out_9133359120722437752);
}
void car_H_29(double *state, double *unused, double *out_5655011086432106654) {
  H_29(state, unused, out_5655011086432106654);
}
void car_h_28(double *state, double *unused, double *out_3761253641822931252) {
  h_28(state, unused, out_3761253641822931252);
}
void car_H_28(double *state, double *unused, double *out_7709333970207914388) {
  H_28(state, unused, out_7709333970207914388);
}
void car_h_31(double *state, double *unused, double *out_1521172363321912403) {
  h_31(state, unused, out_1521172363321912403);
}
void car_H_31(double *state, double *unused, double *out_5395457263348396451) {
  H_31(state, unused, out_5395457263348396451);
}
void car_predict(double *in_x, double *in_P, double *in_Q, double dt) {
  predict(in_x, in_P, in_Q, dt);
}
void car_set_rotational_inertia(double x) {
  set_rotational_inertia(x);
}
void car_set_center_to_front(double x) {
  set_center_to_front(x);
}
void car_set_center_to_rear(double x) {
  set_center_to_rear(x);
}
void car_set_stiffness_front(double x) {
  set_stiffness_front(x);
}
void car_set_stiffness_rear(double x) {
  set_stiffness_rear(x);
}
}

const EKF car = {
  .name = "car",
  .kinds = { 25, 24, 30, 26, 27, 29, 28, 31 },
  .feature_kinds = {  },
  .f_fun = car_f_fun,
  .F_fun = car_F_fun,
  .err_fun = car_err_fun,
  .inv_err_fun = car_inv_err_fun,
  .H_mod_fun = car_H_mod_fun,
  .predict = car_predict,
  .hs = {
    { 25, car_h_25 },
    { 24, car_h_24 },
    { 30, car_h_30 },
    { 26, car_h_26 },
    { 27, car_h_27 },
    { 29, car_h_29 },
    { 28, car_h_28 },
    { 31, car_h_31 },
  },
  .Hs = {
    { 25, car_H_25 },
    { 24, car_H_24 },
    { 30, car_H_30 },
    { 26, car_H_26 },
    { 27, car_H_27 },
    { 29, car_H_29 },
    { 28, car_H_28 },
    { 31, car_H_31 },
  },
  .updates = {
    { 25, car_update_25 },
    { 24, car_update_24 },
    { 30, car_update_30 },
    { 26, car_update_26 },
    { 27, car_update_27 },
    { 29, car_update_29 },
    { 28, car_update_28 },
    { 31, car_update_31 },
  },
  .Hes = {
  },
  .sets = {
    { "rotational_inertia", car_set_rotational_inertia },
    { "center_to_front", car_set_center_to_front },
    { "center_to_rear", car_set_center_to_rear },
    { "stiffness_front", car_set_stiffness_front },
    { "stiffness_rear", car_set_stiffness_rear },
  },
  .extra_routines = {
  },
};

ekf_lib_init(car)
