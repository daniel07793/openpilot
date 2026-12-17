#include "pose.h"

namespace {
#define DIM 18
#define EDIM 18
#define MEDIM 18
typedef void (*Hfun)(double *, double *, double *);
const static double MAHA_THRESH_4 = 7.814727903251177;
const static double MAHA_THRESH_10 = 7.814727903251177;
const static double MAHA_THRESH_13 = 7.814727903251177;
const static double MAHA_THRESH_14 = 7.814727903251177;

/******************************************************************************
 *                      Code generated with SymPy 1.14.0                      *
 *                                                                            *
 *              See http://www.sympy.org/ for more information.               *
 *                                                                            *
 *                         This file is part of 'ekf'                         *
 ******************************************************************************/
void err_fun(double *nom_x, double *delta_x, double *out_1810409068867023721) {
   out_1810409068867023721[0] = delta_x[0] + nom_x[0];
   out_1810409068867023721[1] = delta_x[1] + nom_x[1];
   out_1810409068867023721[2] = delta_x[2] + nom_x[2];
   out_1810409068867023721[3] = delta_x[3] + nom_x[3];
   out_1810409068867023721[4] = delta_x[4] + nom_x[4];
   out_1810409068867023721[5] = delta_x[5] + nom_x[5];
   out_1810409068867023721[6] = delta_x[6] + nom_x[6];
   out_1810409068867023721[7] = delta_x[7] + nom_x[7];
   out_1810409068867023721[8] = delta_x[8] + nom_x[8];
   out_1810409068867023721[9] = delta_x[9] + nom_x[9];
   out_1810409068867023721[10] = delta_x[10] + nom_x[10];
   out_1810409068867023721[11] = delta_x[11] + nom_x[11];
   out_1810409068867023721[12] = delta_x[12] + nom_x[12];
   out_1810409068867023721[13] = delta_x[13] + nom_x[13];
   out_1810409068867023721[14] = delta_x[14] + nom_x[14];
   out_1810409068867023721[15] = delta_x[15] + nom_x[15];
   out_1810409068867023721[16] = delta_x[16] + nom_x[16];
   out_1810409068867023721[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_6036713256194198202) {
   out_6036713256194198202[0] = -nom_x[0] + true_x[0];
   out_6036713256194198202[1] = -nom_x[1] + true_x[1];
   out_6036713256194198202[2] = -nom_x[2] + true_x[2];
   out_6036713256194198202[3] = -nom_x[3] + true_x[3];
   out_6036713256194198202[4] = -nom_x[4] + true_x[4];
   out_6036713256194198202[5] = -nom_x[5] + true_x[5];
   out_6036713256194198202[6] = -nom_x[6] + true_x[6];
   out_6036713256194198202[7] = -nom_x[7] + true_x[7];
   out_6036713256194198202[8] = -nom_x[8] + true_x[8];
   out_6036713256194198202[9] = -nom_x[9] + true_x[9];
   out_6036713256194198202[10] = -nom_x[10] + true_x[10];
   out_6036713256194198202[11] = -nom_x[11] + true_x[11];
   out_6036713256194198202[12] = -nom_x[12] + true_x[12];
   out_6036713256194198202[13] = -nom_x[13] + true_x[13];
   out_6036713256194198202[14] = -nom_x[14] + true_x[14];
   out_6036713256194198202[15] = -nom_x[15] + true_x[15];
   out_6036713256194198202[16] = -nom_x[16] + true_x[16];
   out_6036713256194198202[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_270915212569068594) {
   out_270915212569068594[0] = 1.0;
   out_270915212569068594[1] = 0.0;
   out_270915212569068594[2] = 0.0;
   out_270915212569068594[3] = 0.0;
   out_270915212569068594[4] = 0.0;
   out_270915212569068594[5] = 0.0;
   out_270915212569068594[6] = 0.0;
   out_270915212569068594[7] = 0.0;
   out_270915212569068594[8] = 0.0;
   out_270915212569068594[9] = 0.0;
   out_270915212569068594[10] = 0.0;
   out_270915212569068594[11] = 0.0;
   out_270915212569068594[12] = 0.0;
   out_270915212569068594[13] = 0.0;
   out_270915212569068594[14] = 0.0;
   out_270915212569068594[15] = 0.0;
   out_270915212569068594[16] = 0.0;
   out_270915212569068594[17] = 0.0;
   out_270915212569068594[18] = 0.0;
   out_270915212569068594[19] = 1.0;
   out_270915212569068594[20] = 0.0;
   out_270915212569068594[21] = 0.0;
   out_270915212569068594[22] = 0.0;
   out_270915212569068594[23] = 0.0;
   out_270915212569068594[24] = 0.0;
   out_270915212569068594[25] = 0.0;
   out_270915212569068594[26] = 0.0;
   out_270915212569068594[27] = 0.0;
   out_270915212569068594[28] = 0.0;
   out_270915212569068594[29] = 0.0;
   out_270915212569068594[30] = 0.0;
   out_270915212569068594[31] = 0.0;
   out_270915212569068594[32] = 0.0;
   out_270915212569068594[33] = 0.0;
   out_270915212569068594[34] = 0.0;
   out_270915212569068594[35] = 0.0;
   out_270915212569068594[36] = 0.0;
   out_270915212569068594[37] = 0.0;
   out_270915212569068594[38] = 1.0;
   out_270915212569068594[39] = 0.0;
   out_270915212569068594[40] = 0.0;
   out_270915212569068594[41] = 0.0;
   out_270915212569068594[42] = 0.0;
   out_270915212569068594[43] = 0.0;
   out_270915212569068594[44] = 0.0;
   out_270915212569068594[45] = 0.0;
   out_270915212569068594[46] = 0.0;
   out_270915212569068594[47] = 0.0;
   out_270915212569068594[48] = 0.0;
   out_270915212569068594[49] = 0.0;
   out_270915212569068594[50] = 0.0;
   out_270915212569068594[51] = 0.0;
   out_270915212569068594[52] = 0.0;
   out_270915212569068594[53] = 0.0;
   out_270915212569068594[54] = 0.0;
   out_270915212569068594[55] = 0.0;
   out_270915212569068594[56] = 0.0;
   out_270915212569068594[57] = 1.0;
   out_270915212569068594[58] = 0.0;
   out_270915212569068594[59] = 0.0;
   out_270915212569068594[60] = 0.0;
   out_270915212569068594[61] = 0.0;
   out_270915212569068594[62] = 0.0;
   out_270915212569068594[63] = 0.0;
   out_270915212569068594[64] = 0.0;
   out_270915212569068594[65] = 0.0;
   out_270915212569068594[66] = 0.0;
   out_270915212569068594[67] = 0.0;
   out_270915212569068594[68] = 0.0;
   out_270915212569068594[69] = 0.0;
   out_270915212569068594[70] = 0.0;
   out_270915212569068594[71] = 0.0;
   out_270915212569068594[72] = 0.0;
   out_270915212569068594[73] = 0.0;
   out_270915212569068594[74] = 0.0;
   out_270915212569068594[75] = 0.0;
   out_270915212569068594[76] = 1.0;
   out_270915212569068594[77] = 0.0;
   out_270915212569068594[78] = 0.0;
   out_270915212569068594[79] = 0.0;
   out_270915212569068594[80] = 0.0;
   out_270915212569068594[81] = 0.0;
   out_270915212569068594[82] = 0.0;
   out_270915212569068594[83] = 0.0;
   out_270915212569068594[84] = 0.0;
   out_270915212569068594[85] = 0.0;
   out_270915212569068594[86] = 0.0;
   out_270915212569068594[87] = 0.0;
   out_270915212569068594[88] = 0.0;
   out_270915212569068594[89] = 0.0;
   out_270915212569068594[90] = 0.0;
   out_270915212569068594[91] = 0.0;
   out_270915212569068594[92] = 0.0;
   out_270915212569068594[93] = 0.0;
   out_270915212569068594[94] = 0.0;
   out_270915212569068594[95] = 1.0;
   out_270915212569068594[96] = 0.0;
   out_270915212569068594[97] = 0.0;
   out_270915212569068594[98] = 0.0;
   out_270915212569068594[99] = 0.0;
   out_270915212569068594[100] = 0.0;
   out_270915212569068594[101] = 0.0;
   out_270915212569068594[102] = 0.0;
   out_270915212569068594[103] = 0.0;
   out_270915212569068594[104] = 0.0;
   out_270915212569068594[105] = 0.0;
   out_270915212569068594[106] = 0.0;
   out_270915212569068594[107] = 0.0;
   out_270915212569068594[108] = 0.0;
   out_270915212569068594[109] = 0.0;
   out_270915212569068594[110] = 0.0;
   out_270915212569068594[111] = 0.0;
   out_270915212569068594[112] = 0.0;
   out_270915212569068594[113] = 0.0;
   out_270915212569068594[114] = 1.0;
   out_270915212569068594[115] = 0.0;
   out_270915212569068594[116] = 0.0;
   out_270915212569068594[117] = 0.0;
   out_270915212569068594[118] = 0.0;
   out_270915212569068594[119] = 0.0;
   out_270915212569068594[120] = 0.0;
   out_270915212569068594[121] = 0.0;
   out_270915212569068594[122] = 0.0;
   out_270915212569068594[123] = 0.0;
   out_270915212569068594[124] = 0.0;
   out_270915212569068594[125] = 0.0;
   out_270915212569068594[126] = 0.0;
   out_270915212569068594[127] = 0.0;
   out_270915212569068594[128] = 0.0;
   out_270915212569068594[129] = 0.0;
   out_270915212569068594[130] = 0.0;
   out_270915212569068594[131] = 0.0;
   out_270915212569068594[132] = 0.0;
   out_270915212569068594[133] = 1.0;
   out_270915212569068594[134] = 0.0;
   out_270915212569068594[135] = 0.0;
   out_270915212569068594[136] = 0.0;
   out_270915212569068594[137] = 0.0;
   out_270915212569068594[138] = 0.0;
   out_270915212569068594[139] = 0.0;
   out_270915212569068594[140] = 0.0;
   out_270915212569068594[141] = 0.0;
   out_270915212569068594[142] = 0.0;
   out_270915212569068594[143] = 0.0;
   out_270915212569068594[144] = 0.0;
   out_270915212569068594[145] = 0.0;
   out_270915212569068594[146] = 0.0;
   out_270915212569068594[147] = 0.0;
   out_270915212569068594[148] = 0.0;
   out_270915212569068594[149] = 0.0;
   out_270915212569068594[150] = 0.0;
   out_270915212569068594[151] = 0.0;
   out_270915212569068594[152] = 1.0;
   out_270915212569068594[153] = 0.0;
   out_270915212569068594[154] = 0.0;
   out_270915212569068594[155] = 0.0;
   out_270915212569068594[156] = 0.0;
   out_270915212569068594[157] = 0.0;
   out_270915212569068594[158] = 0.0;
   out_270915212569068594[159] = 0.0;
   out_270915212569068594[160] = 0.0;
   out_270915212569068594[161] = 0.0;
   out_270915212569068594[162] = 0.0;
   out_270915212569068594[163] = 0.0;
   out_270915212569068594[164] = 0.0;
   out_270915212569068594[165] = 0.0;
   out_270915212569068594[166] = 0.0;
   out_270915212569068594[167] = 0.0;
   out_270915212569068594[168] = 0.0;
   out_270915212569068594[169] = 0.0;
   out_270915212569068594[170] = 0.0;
   out_270915212569068594[171] = 1.0;
   out_270915212569068594[172] = 0.0;
   out_270915212569068594[173] = 0.0;
   out_270915212569068594[174] = 0.0;
   out_270915212569068594[175] = 0.0;
   out_270915212569068594[176] = 0.0;
   out_270915212569068594[177] = 0.0;
   out_270915212569068594[178] = 0.0;
   out_270915212569068594[179] = 0.0;
   out_270915212569068594[180] = 0.0;
   out_270915212569068594[181] = 0.0;
   out_270915212569068594[182] = 0.0;
   out_270915212569068594[183] = 0.0;
   out_270915212569068594[184] = 0.0;
   out_270915212569068594[185] = 0.0;
   out_270915212569068594[186] = 0.0;
   out_270915212569068594[187] = 0.0;
   out_270915212569068594[188] = 0.0;
   out_270915212569068594[189] = 0.0;
   out_270915212569068594[190] = 1.0;
   out_270915212569068594[191] = 0.0;
   out_270915212569068594[192] = 0.0;
   out_270915212569068594[193] = 0.0;
   out_270915212569068594[194] = 0.0;
   out_270915212569068594[195] = 0.0;
   out_270915212569068594[196] = 0.0;
   out_270915212569068594[197] = 0.0;
   out_270915212569068594[198] = 0.0;
   out_270915212569068594[199] = 0.0;
   out_270915212569068594[200] = 0.0;
   out_270915212569068594[201] = 0.0;
   out_270915212569068594[202] = 0.0;
   out_270915212569068594[203] = 0.0;
   out_270915212569068594[204] = 0.0;
   out_270915212569068594[205] = 0.0;
   out_270915212569068594[206] = 0.0;
   out_270915212569068594[207] = 0.0;
   out_270915212569068594[208] = 0.0;
   out_270915212569068594[209] = 1.0;
   out_270915212569068594[210] = 0.0;
   out_270915212569068594[211] = 0.0;
   out_270915212569068594[212] = 0.0;
   out_270915212569068594[213] = 0.0;
   out_270915212569068594[214] = 0.0;
   out_270915212569068594[215] = 0.0;
   out_270915212569068594[216] = 0.0;
   out_270915212569068594[217] = 0.0;
   out_270915212569068594[218] = 0.0;
   out_270915212569068594[219] = 0.0;
   out_270915212569068594[220] = 0.0;
   out_270915212569068594[221] = 0.0;
   out_270915212569068594[222] = 0.0;
   out_270915212569068594[223] = 0.0;
   out_270915212569068594[224] = 0.0;
   out_270915212569068594[225] = 0.0;
   out_270915212569068594[226] = 0.0;
   out_270915212569068594[227] = 0.0;
   out_270915212569068594[228] = 1.0;
   out_270915212569068594[229] = 0.0;
   out_270915212569068594[230] = 0.0;
   out_270915212569068594[231] = 0.0;
   out_270915212569068594[232] = 0.0;
   out_270915212569068594[233] = 0.0;
   out_270915212569068594[234] = 0.0;
   out_270915212569068594[235] = 0.0;
   out_270915212569068594[236] = 0.0;
   out_270915212569068594[237] = 0.0;
   out_270915212569068594[238] = 0.0;
   out_270915212569068594[239] = 0.0;
   out_270915212569068594[240] = 0.0;
   out_270915212569068594[241] = 0.0;
   out_270915212569068594[242] = 0.0;
   out_270915212569068594[243] = 0.0;
   out_270915212569068594[244] = 0.0;
   out_270915212569068594[245] = 0.0;
   out_270915212569068594[246] = 0.0;
   out_270915212569068594[247] = 1.0;
   out_270915212569068594[248] = 0.0;
   out_270915212569068594[249] = 0.0;
   out_270915212569068594[250] = 0.0;
   out_270915212569068594[251] = 0.0;
   out_270915212569068594[252] = 0.0;
   out_270915212569068594[253] = 0.0;
   out_270915212569068594[254] = 0.0;
   out_270915212569068594[255] = 0.0;
   out_270915212569068594[256] = 0.0;
   out_270915212569068594[257] = 0.0;
   out_270915212569068594[258] = 0.0;
   out_270915212569068594[259] = 0.0;
   out_270915212569068594[260] = 0.0;
   out_270915212569068594[261] = 0.0;
   out_270915212569068594[262] = 0.0;
   out_270915212569068594[263] = 0.0;
   out_270915212569068594[264] = 0.0;
   out_270915212569068594[265] = 0.0;
   out_270915212569068594[266] = 1.0;
   out_270915212569068594[267] = 0.0;
   out_270915212569068594[268] = 0.0;
   out_270915212569068594[269] = 0.0;
   out_270915212569068594[270] = 0.0;
   out_270915212569068594[271] = 0.0;
   out_270915212569068594[272] = 0.0;
   out_270915212569068594[273] = 0.0;
   out_270915212569068594[274] = 0.0;
   out_270915212569068594[275] = 0.0;
   out_270915212569068594[276] = 0.0;
   out_270915212569068594[277] = 0.0;
   out_270915212569068594[278] = 0.0;
   out_270915212569068594[279] = 0.0;
   out_270915212569068594[280] = 0.0;
   out_270915212569068594[281] = 0.0;
   out_270915212569068594[282] = 0.0;
   out_270915212569068594[283] = 0.0;
   out_270915212569068594[284] = 0.0;
   out_270915212569068594[285] = 1.0;
   out_270915212569068594[286] = 0.0;
   out_270915212569068594[287] = 0.0;
   out_270915212569068594[288] = 0.0;
   out_270915212569068594[289] = 0.0;
   out_270915212569068594[290] = 0.0;
   out_270915212569068594[291] = 0.0;
   out_270915212569068594[292] = 0.0;
   out_270915212569068594[293] = 0.0;
   out_270915212569068594[294] = 0.0;
   out_270915212569068594[295] = 0.0;
   out_270915212569068594[296] = 0.0;
   out_270915212569068594[297] = 0.0;
   out_270915212569068594[298] = 0.0;
   out_270915212569068594[299] = 0.0;
   out_270915212569068594[300] = 0.0;
   out_270915212569068594[301] = 0.0;
   out_270915212569068594[302] = 0.0;
   out_270915212569068594[303] = 0.0;
   out_270915212569068594[304] = 1.0;
   out_270915212569068594[305] = 0.0;
   out_270915212569068594[306] = 0.0;
   out_270915212569068594[307] = 0.0;
   out_270915212569068594[308] = 0.0;
   out_270915212569068594[309] = 0.0;
   out_270915212569068594[310] = 0.0;
   out_270915212569068594[311] = 0.0;
   out_270915212569068594[312] = 0.0;
   out_270915212569068594[313] = 0.0;
   out_270915212569068594[314] = 0.0;
   out_270915212569068594[315] = 0.0;
   out_270915212569068594[316] = 0.0;
   out_270915212569068594[317] = 0.0;
   out_270915212569068594[318] = 0.0;
   out_270915212569068594[319] = 0.0;
   out_270915212569068594[320] = 0.0;
   out_270915212569068594[321] = 0.0;
   out_270915212569068594[322] = 0.0;
   out_270915212569068594[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_413581370094622504) {
   out_413581370094622504[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_413581370094622504[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_413581370094622504[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_413581370094622504[3] = dt*state[12] + state[3];
   out_413581370094622504[4] = dt*state[13] + state[4];
   out_413581370094622504[5] = dt*state[14] + state[5];
   out_413581370094622504[6] = state[6];
   out_413581370094622504[7] = state[7];
   out_413581370094622504[8] = state[8];
   out_413581370094622504[9] = state[9];
   out_413581370094622504[10] = state[10];
   out_413581370094622504[11] = state[11];
   out_413581370094622504[12] = state[12];
   out_413581370094622504[13] = state[13];
   out_413581370094622504[14] = state[14];
   out_413581370094622504[15] = state[15];
   out_413581370094622504[16] = state[16];
   out_413581370094622504[17] = state[17];
}
void F_fun(double *state, double dt, double *out_7938226956843590259) {
   out_7938226956843590259[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7938226956843590259[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7938226956843590259[2] = 0;
   out_7938226956843590259[3] = 0;
   out_7938226956843590259[4] = 0;
   out_7938226956843590259[5] = 0;
   out_7938226956843590259[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7938226956843590259[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7938226956843590259[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_7938226956843590259[9] = 0;
   out_7938226956843590259[10] = 0;
   out_7938226956843590259[11] = 0;
   out_7938226956843590259[12] = 0;
   out_7938226956843590259[13] = 0;
   out_7938226956843590259[14] = 0;
   out_7938226956843590259[15] = 0;
   out_7938226956843590259[16] = 0;
   out_7938226956843590259[17] = 0;
   out_7938226956843590259[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7938226956843590259[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7938226956843590259[20] = 0;
   out_7938226956843590259[21] = 0;
   out_7938226956843590259[22] = 0;
   out_7938226956843590259[23] = 0;
   out_7938226956843590259[24] = 0;
   out_7938226956843590259[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7938226956843590259[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_7938226956843590259[27] = 0;
   out_7938226956843590259[28] = 0;
   out_7938226956843590259[29] = 0;
   out_7938226956843590259[30] = 0;
   out_7938226956843590259[31] = 0;
   out_7938226956843590259[32] = 0;
   out_7938226956843590259[33] = 0;
   out_7938226956843590259[34] = 0;
   out_7938226956843590259[35] = 0;
   out_7938226956843590259[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7938226956843590259[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7938226956843590259[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7938226956843590259[39] = 0;
   out_7938226956843590259[40] = 0;
   out_7938226956843590259[41] = 0;
   out_7938226956843590259[42] = 0;
   out_7938226956843590259[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7938226956843590259[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_7938226956843590259[45] = 0;
   out_7938226956843590259[46] = 0;
   out_7938226956843590259[47] = 0;
   out_7938226956843590259[48] = 0;
   out_7938226956843590259[49] = 0;
   out_7938226956843590259[50] = 0;
   out_7938226956843590259[51] = 0;
   out_7938226956843590259[52] = 0;
   out_7938226956843590259[53] = 0;
   out_7938226956843590259[54] = 0;
   out_7938226956843590259[55] = 0;
   out_7938226956843590259[56] = 0;
   out_7938226956843590259[57] = 1;
   out_7938226956843590259[58] = 0;
   out_7938226956843590259[59] = 0;
   out_7938226956843590259[60] = 0;
   out_7938226956843590259[61] = 0;
   out_7938226956843590259[62] = 0;
   out_7938226956843590259[63] = 0;
   out_7938226956843590259[64] = 0;
   out_7938226956843590259[65] = 0;
   out_7938226956843590259[66] = dt;
   out_7938226956843590259[67] = 0;
   out_7938226956843590259[68] = 0;
   out_7938226956843590259[69] = 0;
   out_7938226956843590259[70] = 0;
   out_7938226956843590259[71] = 0;
   out_7938226956843590259[72] = 0;
   out_7938226956843590259[73] = 0;
   out_7938226956843590259[74] = 0;
   out_7938226956843590259[75] = 0;
   out_7938226956843590259[76] = 1;
   out_7938226956843590259[77] = 0;
   out_7938226956843590259[78] = 0;
   out_7938226956843590259[79] = 0;
   out_7938226956843590259[80] = 0;
   out_7938226956843590259[81] = 0;
   out_7938226956843590259[82] = 0;
   out_7938226956843590259[83] = 0;
   out_7938226956843590259[84] = 0;
   out_7938226956843590259[85] = dt;
   out_7938226956843590259[86] = 0;
   out_7938226956843590259[87] = 0;
   out_7938226956843590259[88] = 0;
   out_7938226956843590259[89] = 0;
   out_7938226956843590259[90] = 0;
   out_7938226956843590259[91] = 0;
   out_7938226956843590259[92] = 0;
   out_7938226956843590259[93] = 0;
   out_7938226956843590259[94] = 0;
   out_7938226956843590259[95] = 1;
   out_7938226956843590259[96] = 0;
   out_7938226956843590259[97] = 0;
   out_7938226956843590259[98] = 0;
   out_7938226956843590259[99] = 0;
   out_7938226956843590259[100] = 0;
   out_7938226956843590259[101] = 0;
   out_7938226956843590259[102] = 0;
   out_7938226956843590259[103] = 0;
   out_7938226956843590259[104] = dt;
   out_7938226956843590259[105] = 0;
   out_7938226956843590259[106] = 0;
   out_7938226956843590259[107] = 0;
   out_7938226956843590259[108] = 0;
   out_7938226956843590259[109] = 0;
   out_7938226956843590259[110] = 0;
   out_7938226956843590259[111] = 0;
   out_7938226956843590259[112] = 0;
   out_7938226956843590259[113] = 0;
   out_7938226956843590259[114] = 1;
   out_7938226956843590259[115] = 0;
   out_7938226956843590259[116] = 0;
   out_7938226956843590259[117] = 0;
   out_7938226956843590259[118] = 0;
   out_7938226956843590259[119] = 0;
   out_7938226956843590259[120] = 0;
   out_7938226956843590259[121] = 0;
   out_7938226956843590259[122] = 0;
   out_7938226956843590259[123] = 0;
   out_7938226956843590259[124] = 0;
   out_7938226956843590259[125] = 0;
   out_7938226956843590259[126] = 0;
   out_7938226956843590259[127] = 0;
   out_7938226956843590259[128] = 0;
   out_7938226956843590259[129] = 0;
   out_7938226956843590259[130] = 0;
   out_7938226956843590259[131] = 0;
   out_7938226956843590259[132] = 0;
   out_7938226956843590259[133] = 1;
   out_7938226956843590259[134] = 0;
   out_7938226956843590259[135] = 0;
   out_7938226956843590259[136] = 0;
   out_7938226956843590259[137] = 0;
   out_7938226956843590259[138] = 0;
   out_7938226956843590259[139] = 0;
   out_7938226956843590259[140] = 0;
   out_7938226956843590259[141] = 0;
   out_7938226956843590259[142] = 0;
   out_7938226956843590259[143] = 0;
   out_7938226956843590259[144] = 0;
   out_7938226956843590259[145] = 0;
   out_7938226956843590259[146] = 0;
   out_7938226956843590259[147] = 0;
   out_7938226956843590259[148] = 0;
   out_7938226956843590259[149] = 0;
   out_7938226956843590259[150] = 0;
   out_7938226956843590259[151] = 0;
   out_7938226956843590259[152] = 1;
   out_7938226956843590259[153] = 0;
   out_7938226956843590259[154] = 0;
   out_7938226956843590259[155] = 0;
   out_7938226956843590259[156] = 0;
   out_7938226956843590259[157] = 0;
   out_7938226956843590259[158] = 0;
   out_7938226956843590259[159] = 0;
   out_7938226956843590259[160] = 0;
   out_7938226956843590259[161] = 0;
   out_7938226956843590259[162] = 0;
   out_7938226956843590259[163] = 0;
   out_7938226956843590259[164] = 0;
   out_7938226956843590259[165] = 0;
   out_7938226956843590259[166] = 0;
   out_7938226956843590259[167] = 0;
   out_7938226956843590259[168] = 0;
   out_7938226956843590259[169] = 0;
   out_7938226956843590259[170] = 0;
   out_7938226956843590259[171] = 1;
   out_7938226956843590259[172] = 0;
   out_7938226956843590259[173] = 0;
   out_7938226956843590259[174] = 0;
   out_7938226956843590259[175] = 0;
   out_7938226956843590259[176] = 0;
   out_7938226956843590259[177] = 0;
   out_7938226956843590259[178] = 0;
   out_7938226956843590259[179] = 0;
   out_7938226956843590259[180] = 0;
   out_7938226956843590259[181] = 0;
   out_7938226956843590259[182] = 0;
   out_7938226956843590259[183] = 0;
   out_7938226956843590259[184] = 0;
   out_7938226956843590259[185] = 0;
   out_7938226956843590259[186] = 0;
   out_7938226956843590259[187] = 0;
   out_7938226956843590259[188] = 0;
   out_7938226956843590259[189] = 0;
   out_7938226956843590259[190] = 1;
   out_7938226956843590259[191] = 0;
   out_7938226956843590259[192] = 0;
   out_7938226956843590259[193] = 0;
   out_7938226956843590259[194] = 0;
   out_7938226956843590259[195] = 0;
   out_7938226956843590259[196] = 0;
   out_7938226956843590259[197] = 0;
   out_7938226956843590259[198] = 0;
   out_7938226956843590259[199] = 0;
   out_7938226956843590259[200] = 0;
   out_7938226956843590259[201] = 0;
   out_7938226956843590259[202] = 0;
   out_7938226956843590259[203] = 0;
   out_7938226956843590259[204] = 0;
   out_7938226956843590259[205] = 0;
   out_7938226956843590259[206] = 0;
   out_7938226956843590259[207] = 0;
   out_7938226956843590259[208] = 0;
   out_7938226956843590259[209] = 1;
   out_7938226956843590259[210] = 0;
   out_7938226956843590259[211] = 0;
   out_7938226956843590259[212] = 0;
   out_7938226956843590259[213] = 0;
   out_7938226956843590259[214] = 0;
   out_7938226956843590259[215] = 0;
   out_7938226956843590259[216] = 0;
   out_7938226956843590259[217] = 0;
   out_7938226956843590259[218] = 0;
   out_7938226956843590259[219] = 0;
   out_7938226956843590259[220] = 0;
   out_7938226956843590259[221] = 0;
   out_7938226956843590259[222] = 0;
   out_7938226956843590259[223] = 0;
   out_7938226956843590259[224] = 0;
   out_7938226956843590259[225] = 0;
   out_7938226956843590259[226] = 0;
   out_7938226956843590259[227] = 0;
   out_7938226956843590259[228] = 1;
   out_7938226956843590259[229] = 0;
   out_7938226956843590259[230] = 0;
   out_7938226956843590259[231] = 0;
   out_7938226956843590259[232] = 0;
   out_7938226956843590259[233] = 0;
   out_7938226956843590259[234] = 0;
   out_7938226956843590259[235] = 0;
   out_7938226956843590259[236] = 0;
   out_7938226956843590259[237] = 0;
   out_7938226956843590259[238] = 0;
   out_7938226956843590259[239] = 0;
   out_7938226956843590259[240] = 0;
   out_7938226956843590259[241] = 0;
   out_7938226956843590259[242] = 0;
   out_7938226956843590259[243] = 0;
   out_7938226956843590259[244] = 0;
   out_7938226956843590259[245] = 0;
   out_7938226956843590259[246] = 0;
   out_7938226956843590259[247] = 1;
   out_7938226956843590259[248] = 0;
   out_7938226956843590259[249] = 0;
   out_7938226956843590259[250] = 0;
   out_7938226956843590259[251] = 0;
   out_7938226956843590259[252] = 0;
   out_7938226956843590259[253] = 0;
   out_7938226956843590259[254] = 0;
   out_7938226956843590259[255] = 0;
   out_7938226956843590259[256] = 0;
   out_7938226956843590259[257] = 0;
   out_7938226956843590259[258] = 0;
   out_7938226956843590259[259] = 0;
   out_7938226956843590259[260] = 0;
   out_7938226956843590259[261] = 0;
   out_7938226956843590259[262] = 0;
   out_7938226956843590259[263] = 0;
   out_7938226956843590259[264] = 0;
   out_7938226956843590259[265] = 0;
   out_7938226956843590259[266] = 1;
   out_7938226956843590259[267] = 0;
   out_7938226956843590259[268] = 0;
   out_7938226956843590259[269] = 0;
   out_7938226956843590259[270] = 0;
   out_7938226956843590259[271] = 0;
   out_7938226956843590259[272] = 0;
   out_7938226956843590259[273] = 0;
   out_7938226956843590259[274] = 0;
   out_7938226956843590259[275] = 0;
   out_7938226956843590259[276] = 0;
   out_7938226956843590259[277] = 0;
   out_7938226956843590259[278] = 0;
   out_7938226956843590259[279] = 0;
   out_7938226956843590259[280] = 0;
   out_7938226956843590259[281] = 0;
   out_7938226956843590259[282] = 0;
   out_7938226956843590259[283] = 0;
   out_7938226956843590259[284] = 0;
   out_7938226956843590259[285] = 1;
   out_7938226956843590259[286] = 0;
   out_7938226956843590259[287] = 0;
   out_7938226956843590259[288] = 0;
   out_7938226956843590259[289] = 0;
   out_7938226956843590259[290] = 0;
   out_7938226956843590259[291] = 0;
   out_7938226956843590259[292] = 0;
   out_7938226956843590259[293] = 0;
   out_7938226956843590259[294] = 0;
   out_7938226956843590259[295] = 0;
   out_7938226956843590259[296] = 0;
   out_7938226956843590259[297] = 0;
   out_7938226956843590259[298] = 0;
   out_7938226956843590259[299] = 0;
   out_7938226956843590259[300] = 0;
   out_7938226956843590259[301] = 0;
   out_7938226956843590259[302] = 0;
   out_7938226956843590259[303] = 0;
   out_7938226956843590259[304] = 1;
   out_7938226956843590259[305] = 0;
   out_7938226956843590259[306] = 0;
   out_7938226956843590259[307] = 0;
   out_7938226956843590259[308] = 0;
   out_7938226956843590259[309] = 0;
   out_7938226956843590259[310] = 0;
   out_7938226956843590259[311] = 0;
   out_7938226956843590259[312] = 0;
   out_7938226956843590259[313] = 0;
   out_7938226956843590259[314] = 0;
   out_7938226956843590259[315] = 0;
   out_7938226956843590259[316] = 0;
   out_7938226956843590259[317] = 0;
   out_7938226956843590259[318] = 0;
   out_7938226956843590259[319] = 0;
   out_7938226956843590259[320] = 0;
   out_7938226956843590259[321] = 0;
   out_7938226956843590259[322] = 0;
   out_7938226956843590259[323] = 1;
}
void h_4(double *state, double *unused, double *out_9049170355623040119) {
   out_9049170355623040119[0] = state[6] + state[9];
   out_9049170355623040119[1] = state[7] + state[10];
   out_9049170355623040119[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_2881001328160682841) {
   out_2881001328160682841[0] = 0;
   out_2881001328160682841[1] = 0;
   out_2881001328160682841[2] = 0;
   out_2881001328160682841[3] = 0;
   out_2881001328160682841[4] = 0;
   out_2881001328160682841[5] = 0;
   out_2881001328160682841[6] = 1;
   out_2881001328160682841[7] = 0;
   out_2881001328160682841[8] = 0;
   out_2881001328160682841[9] = 1;
   out_2881001328160682841[10] = 0;
   out_2881001328160682841[11] = 0;
   out_2881001328160682841[12] = 0;
   out_2881001328160682841[13] = 0;
   out_2881001328160682841[14] = 0;
   out_2881001328160682841[15] = 0;
   out_2881001328160682841[16] = 0;
   out_2881001328160682841[17] = 0;
   out_2881001328160682841[18] = 0;
   out_2881001328160682841[19] = 0;
   out_2881001328160682841[20] = 0;
   out_2881001328160682841[21] = 0;
   out_2881001328160682841[22] = 0;
   out_2881001328160682841[23] = 0;
   out_2881001328160682841[24] = 0;
   out_2881001328160682841[25] = 1;
   out_2881001328160682841[26] = 0;
   out_2881001328160682841[27] = 0;
   out_2881001328160682841[28] = 1;
   out_2881001328160682841[29] = 0;
   out_2881001328160682841[30] = 0;
   out_2881001328160682841[31] = 0;
   out_2881001328160682841[32] = 0;
   out_2881001328160682841[33] = 0;
   out_2881001328160682841[34] = 0;
   out_2881001328160682841[35] = 0;
   out_2881001328160682841[36] = 0;
   out_2881001328160682841[37] = 0;
   out_2881001328160682841[38] = 0;
   out_2881001328160682841[39] = 0;
   out_2881001328160682841[40] = 0;
   out_2881001328160682841[41] = 0;
   out_2881001328160682841[42] = 0;
   out_2881001328160682841[43] = 0;
   out_2881001328160682841[44] = 1;
   out_2881001328160682841[45] = 0;
   out_2881001328160682841[46] = 0;
   out_2881001328160682841[47] = 1;
   out_2881001328160682841[48] = 0;
   out_2881001328160682841[49] = 0;
   out_2881001328160682841[50] = 0;
   out_2881001328160682841[51] = 0;
   out_2881001328160682841[52] = 0;
   out_2881001328160682841[53] = 0;
}
void h_10(double *state, double *unused, double *out_2180383579900466147) {
   out_2180383579900466147[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_2180383579900466147[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_2180383579900466147[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_2345382719370593258) {
   out_2345382719370593258[0] = 0;
   out_2345382719370593258[1] = 9.8100000000000005*cos(state[1]);
   out_2345382719370593258[2] = 0;
   out_2345382719370593258[3] = 0;
   out_2345382719370593258[4] = -state[8];
   out_2345382719370593258[5] = state[7];
   out_2345382719370593258[6] = 0;
   out_2345382719370593258[7] = state[5];
   out_2345382719370593258[8] = -state[4];
   out_2345382719370593258[9] = 0;
   out_2345382719370593258[10] = 0;
   out_2345382719370593258[11] = 0;
   out_2345382719370593258[12] = 1;
   out_2345382719370593258[13] = 0;
   out_2345382719370593258[14] = 0;
   out_2345382719370593258[15] = 1;
   out_2345382719370593258[16] = 0;
   out_2345382719370593258[17] = 0;
   out_2345382719370593258[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_2345382719370593258[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_2345382719370593258[20] = 0;
   out_2345382719370593258[21] = state[8];
   out_2345382719370593258[22] = 0;
   out_2345382719370593258[23] = -state[6];
   out_2345382719370593258[24] = -state[5];
   out_2345382719370593258[25] = 0;
   out_2345382719370593258[26] = state[3];
   out_2345382719370593258[27] = 0;
   out_2345382719370593258[28] = 0;
   out_2345382719370593258[29] = 0;
   out_2345382719370593258[30] = 0;
   out_2345382719370593258[31] = 1;
   out_2345382719370593258[32] = 0;
   out_2345382719370593258[33] = 0;
   out_2345382719370593258[34] = 1;
   out_2345382719370593258[35] = 0;
   out_2345382719370593258[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_2345382719370593258[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_2345382719370593258[38] = 0;
   out_2345382719370593258[39] = -state[7];
   out_2345382719370593258[40] = state[6];
   out_2345382719370593258[41] = 0;
   out_2345382719370593258[42] = state[4];
   out_2345382719370593258[43] = -state[3];
   out_2345382719370593258[44] = 0;
   out_2345382719370593258[45] = 0;
   out_2345382719370593258[46] = 0;
   out_2345382719370593258[47] = 0;
   out_2345382719370593258[48] = 0;
   out_2345382719370593258[49] = 0;
   out_2345382719370593258[50] = 1;
   out_2345382719370593258[51] = 0;
   out_2345382719370593258[52] = 0;
   out_2345382719370593258[53] = 1;
}
void h_13(double *state, double *unused, double *out_8844227629481509733) {
   out_8844227629481509733[0] = state[3];
   out_8844227629481509733[1] = state[4];
   out_8844227629481509733[2] = state[5];
}
void H_13(double *state, double *unused, double *out_331272497171649960) {
   out_331272497171649960[0] = 0;
   out_331272497171649960[1] = 0;
   out_331272497171649960[2] = 0;
   out_331272497171649960[3] = 1;
   out_331272497171649960[4] = 0;
   out_331272497171649960[5] = 0;
   out_331272497171649960[6] = 0;
   out_331272497171649960[7] = 0;
   out_331272497171649960[8] = 0;
   out_331272497171649960[9] = 0;
   out_331272497171649960[10] = 0;
   out_331272497171649960[11] = 0;
   out_331272497171649960[12] = 0;
   out_331272497171649960[13] = 0;
   out_331272497171649960[14] = 0;
   out_331272497171649960[15] = 0;
   out_331272497171649960[16] = 0;
   out_331272497171649960[17] = 0;
   out_331272497171649960[18] = 0;
   out_331272497171649960[19] = 0;
   out_331272497171649960[20] = 0;
   out_331272497171649960[21] = 0;
   out_331272497171649960[22] = 1;
   out_331272497171649960[23] = 0;
   out_331272497171649960[24] = 0;
   out_331272497171649960[25] = 0;
   out_331272497171649960[26] = 0;
   out_331272497171649960[27] = 0;
   out_331272497171649960[28] = 0;
   out_331272497171649960[29] = 0;
   out_331272497171649960[30] = 0;
   out_331272497171649960[31] = 0;
   out_331272497171649960[32] = 0;
   out_331272497171649960[33] = 0;
   out_331272497171649960[34] = 0;
   out_331272497171649960[35] = 0;
   out_331272497171649960[36] = 0;
   out_331272497171649960[37] = 0;
   out_331272497171649960[38] = 0;
   out_331272497171649960[39] = 0;
   out_331272497171649960[40] = 0;
   out_331272497171649960[41] = 1;
   out_331272497171649960[42] = 0;
   out_331272497171649960[43] = 0;
   out_331272497171649960[44] = 0;
   out_331272497171649960[45] = 0;
   out_331272497171649960[46] = 0;
   out_331272497171649960[47] = 0;
   out_331272497171649960[48] = 0;
   out_331272497171649960[49] = 0;
   out_331272497171649960[50] = 0;
   out_331272497171649960[51] = 0;
   out_331272497171649960[52] = 0;
   out_331272497171649960[53] = 0;
}
void h_14(double *state, double *unused, double *out_7899747560007053365) {
   out_7899747560007053365[0] = state[6];
   out_7899747560007053365[1] = state[7];
   out_7899747560007053365[2] = state[8];
}
void H_14(double *state, double *unused, double *out_5963789760456055137) {
   out_5963789760456055137[0] = 0;
   out_5963789760456055137[1] = 0;
   out_5963789760456055137[2] = 0;
   out_5963789760456055137[3] = 0;
   out_5963789760456055137[4] = 0;
   out_5963789760456055137[5] = 0;
   out_5963789760456055137[6] = 1;
   out_5963789760456055137[7] = 0;
   out_5963789760456055137[8] = 0;
   out_5963789760456055137[9] = 0;
   out_5963789760456055137[10] = 0;
   out_5963789760456055137[11] = 0;
   out_5963789760456055137[12] = 0;
   out_5963789760456055137[13] = 0;
   out_5963789760456055137[14] = 0;
   out_5963789760456055137[15] = 0;
   out_5963789760456055137[16] = 0;
   out_5963789760456055137[17] = 0;
   out_5963789760456055137[18] = 0;
   out_5963789760456055137[19] = 0;
   out_5963789760456055137[20] = 0;
   out_5963789760456055137[21] = 0;
   out_5963789760456055137[22] = 0;
   out_5963789760456055137[23] = 0;
   out_5963789760456055137[24] = 0;
   out_5963789760456055137[25] = 1;
   out_5963789760456055137[26] = 0;
   out_5963789760456055137[27] = 0;
   out_5963789760456055137[28] = 0;
   out_5963789760456055137[29] = 0;
   out_5963789760456055137[30] = 0;
   out_5963789760456055137[31] = 0;
   out_5963789760456055137[32] = 0;
   out_5963789760456055137[33] = 0;
   out_5963789760456055137[34] = 0;
   out_5963789760456055137[35] = 0;
   out_5963789760456055137[36] = 0;
   out_5963789760456055137[37] = 0;
   out_5963789760456055137[38] = 0;
   out_5963789760456055137[39] = 0;
   out_5963789760456055137[40] = 0;
   out_5963789760456055137[41] = 0;
   out_5963789760456055137[42] = 0;
   out_5963789760456055137[43] = 0;
   out_5963789760456055137[44] = 1;
   out_5963789760456055137[45] = 0;
   out_5963789760456055137[46] = 0;
   out_5963789760456055137[47] = 0;
   out_5963789760456055137[48] = 0;
   out_5963789760456055137[49] = 0;
   out_5963789760456055137[50] = 0;
   out_5963789760456055137[51] = 0;
   out_5963789760456055137[52] = 0;
   out_5963789760456055137[53] = 0;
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

void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_4, H_4, NULL, in_z, in_R, in_ea, MAHA_THRESH_4);
}
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_10, H_10, NULL, in_z, in_R, in_ea, MAHA_THRESH_10);
}
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_13, H_13, NULL, in_z, in_R, in_ea, MAHA_THRESH_13);
}
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_14, H_14, NULL, in_z, in_R, in_ea, MAHA_THRESH_14);
}
void pose_err_fun(double *nom_x, double *delta_x, double *out_1810409068867023721) {
  err_fun(nom_x, delta_x, out_1810409068867023721);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_6036713256194198202) {
  inv_err_fun(nom_x, true_x, out_6036713256194198202);
}
void pose_H_mod_fun(double *state, double *out_270915212569068594) {
  H_mod_fun(state, out_270915212569068594);
}
void pose_f_fun(double *state, double dt, double *out_413581370094622504) {
  f_fun(state,  dt, out_413581370094622504);
}
void pose_F_fun(double *state, double dt, double *out_7938226956843590259) {
  F_fun(state,  dt, out_7938226956843590259);
}
void pose_h_4(double *state, double *unused, double *out_9049170355623040119) {
  h_4(state, unused, out_9049170355623040119);
}
void pose_H_4(double *state, double *unused, double *out_2881001328160682841) {
  H_4(state, unused, out_2881001328160682841);
}
void pose_h_10(double *state, double *unused, double *out_2180383579900466147) {
  h_10(state, unused, out_2180383579900466147);
}
void pose_H_10(double *state, double *unused, double *out_2345382719370593258) {
  H_10(state, unused, out_2345382719370593258);
}
void pose_h_13(double *state, double *unused, double *out_8844227629481509733) {
  h_13(state, unused, out_8844227629481509733);
}
void pose_H_13(double *state, double *unused, double *out_331272497171649960) {
  H_13(state, unused, out_331272497171649960);
}
void pose_h_14(double *state, double *unused, double *out_7899747560007053365) {
  h_14(state, unused, out_7899747560007053365);
}
void pose_H_14(double *state, double *unused, double *out_5963789760456055137) {
  H_14(state, unused, out_5963789760456055137);
}
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt) {
  predict(in_x, in_P, in_Q, dt);
}
}

const EKF pose = {
  .name = "pose",
  .kinds = { 4, 10, 13, 14 },
  .feature_kinds = {  },
  .f_fun = pose_f_fun,
  .F_fun = pose_F_fun,
  .err_fun = pose_err_fun,
  .inv_err_fun = pose_inv_err_fun,
  .H_mod_fun = pose_H_mod_fun,
  .predict = pose_predict,
  .hs = {
    { 4, pose_h_4 },
    { 10, pose_h_10 },
    { 13, pose_h_13 },
    { 14, pose_h_14 },
  },
  .Hs = {
    { 4, pose_H_4 },
    { 10, pose_H_10 },
    { 13, pose_H_13 },
    { 14, pose_H_14 },
  },
  .updates = {
    { 4, pose_update_4 },
    { 10, pose_update_10 },
    { 13, pose_update_13 },
    { 14, pose_update_14 },
  },
  .Hes = {
  },
  .sets = {
  },
  .extra_routines = {
  },
};

ekf_lib_init(pose)
