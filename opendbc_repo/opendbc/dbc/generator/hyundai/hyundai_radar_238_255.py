#!/usr/bin/env python3
"""
Copyright (c) 2021-, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""


def _comment(*parts: str) -> str:
  return " ".join(parts)


N_OBJECTS = 10
BASE_ADDR = 0x238

RADAR_238_255_MESSAGE_COMMENT = _comment(
  "MRR-20 object list on classic CAN: ten objects of three 8-byte frames at 33.3 Hz. Object k is 0x238+3k (this frame),",
  "+1 (RADAR_TRACK_B) and +2 (RADAR_TRACK_C). Decoded on HYUNDAI_CUSTIN_1ST_GEN (KU__ SCC F-CUP 1.00 1.02 99110-O3000).",
  "The frames keep arriving with live objects after the radar is disabled for openpilot longitudinal.",
  "An object mostly stays in its slot but can move to another one, so identify it by TRACK_ID, not by address.",
  "An empty slot has bytes 0-4 all zero.",
  "Above about 15 m/s ego speed the list holds almost only objects moving in the ego direction: stationary objects",
  "were 42 percent of the list at 5-10 m/s and 0.1 percent above 20 m/s.",
)

RADAR_238_255_SIGNAL_COMMENTS = (
  ("LONG_DIST", _comment(
    "Longitudinal distance. Against stock SCC11 ACC_ObjDist for the same lead it reads about 0.4 m longer below 40 m",
    "and 1-2 m shorter beyond 50 m; which of the two is closer to the truth is not known.",
  )),
  ("MOTION_CLASS", _comment(
    "Target motion class, partly identified: 5 was only seen on objects within 1.5 m/s of standing still,",
    "4 is mostly oncoming or slow, 1/2/3/6 are moving. A stationary object does not always read 5.",
  )),
  ("LAT_DIST", _comment(
    "Lateral position, positive right. Objects the radar puts in the left, right and second left lane (LANE in",
    "RADAR_TRACK_C) sit at a median of -3.6, +3.2 and -7.2 m, and the vision lead agrees (-1.3 vs -1.2 m, +1.2 vs +1.6 m),",
    "so the scale is right to about 10 percent.",
  )),
  ("ABS_SPEED", _comment(
    "Longitudinal speed over ground, not relative: a stationary object reads 0 at any ego speed.",
    "Against ego speed plus SCC11 ACC_ObjRelSpd over 508 s of stock ACC following: median error -0.13 m/s, MAD 0.13 m/s.",
  )),
  ("MSG_COUNTER", "2-bit transmit counter."),
  ("REL_LAT_SPEED", "Lateral speed relative to ego, positive right. Matches the derivative of LAT_DIST (correlation 0.90)."),
  ("TRACK_ID", _comment(
    "6-bit track id, constant for the life of a track and unique among the objects of a cycle.",
    "RADAR_TRACK_B and RADAR_TRACK_C of the same object carry the same id.",
  )),
)

RADAR_238_255_B_SIGNAL_COMMENTS = (
  ("NEW_SIGNAL_2", "Unknown flag, set on 0.4 percent of objects."),
  ("RIGHT_EDGE_ANGLE", _comment(
    "Azimuth of the object's right edge, raw: about 0.025 deg per count, positive right, zero near 3915 (not pinned down).",
    "Beyond 30 m, distance times the angle between the two edges matches WIDTH in RADAR_TRACK_C (ratio 1.00-1.07,",
    "correlation 0.89 beyond 60 m); closer in the edges read narrower than WIDTH.",
  )),
  ("LEFT_EDGE_ANGLE", "Azimuth of the object's left edge, see RIGHT_EDGE_ANGLE."),
  ("NEW_SIGNAL_3", "Unknown motion-related category: 1 on 97 percent of objects moving in the ego direction, 2 and 0 mostly on standing ones."),
  ("ORIENTATION_ANGLE", _comment(
    "Likely the object's heading relative to ego, raw: centered on 1117 with 90 percent of moving objects within 20 counts.",
    "Where lateral over longitudinal speed gives a heading beyond 3 deg it follows it at about 0.17 deg per count",
    "(correlation 0.58). 2232 and 0 are rare special values.",
  )),
  ("NEW_SIGNAL_5", _comment(
    "Unknown motion category: 8 is moving in the ego direction (67 percent of objects), 0 is standing,",
    "3 and 5 are mostly oncoming, 4 is standing or oncoming on the left.",
  )),
  ("ABS_ACCEL", _comment(
    "Longitudinal acceleration over ground. Scale unconfirmed: the derivative of ABS_SPEED runs 0.06-0.07 m/s^2 per count",
    "from -1 to +2.4 m/s^2, so 1/16 is assumed.",
  )),
)

RADAR_238_255_C_SIGNAL_COMMENTS = (
  ("LANE", _comment(
    "Lane the radar assigns the object to. Median LAT_DIST per value: 1 (ego lane) +0.1 m, 2 (left) -3.6 m, 3 (right) +3.2 m,",
    "4 (second left) -7.2 m, 5 (second right) +5.5 m. 0 is unassigned and covers half of all objects.",
  )),
  ("OBJECT_CLASS", _comment(
    "Size class, names not confirmed: 0 has a median WIDTH of 0.6 m and is standing half of the time, 1 is car sized (1.65 m,",
    "62 percent of objects), 3 is truck sized (2.45 m), 2, 4 and 5 are rare and 2.15-2.5 m wide.",
  )),
  ("NEW_SIGNAL_8", "Unknown. Changes in about 1 percent of cycles; 23 goes with class 0 objects, 20 with cars, 16 with trucks."),
  ("WIDTH", _comment(
    "Object width. 1.65 m is by far the most common value and looks like the default for a car; it agrees with the width",
    "the two edge angles of RADAR_TRACK_B give beyond 30 m.",
  )),
  ("NEW_SIGNAL_11", "Unknown score: median 58 within 5 m of the ego axis at any distance, 49 at 5-10 m to the side, 20 beyond 10 m."),
  ("CYCLE_COUNTER", "Radar cycle counter, about 36 counts per second, the same value in every object of a cycle."),
  ("AGE", "Track age in radar cycles. Saturates at 2047."),
)


def generate():
  parts = []
  parts.append("""
VERSION ""


NS_ :
    NS_DESC_
    CM_
    BA_DEF_
    BA_
    VAL_
    CAT_DEF_
    CAT_
    FILTER
    BA_DEF_DEF_
    EV_DATA_
    ENVVAR_DATA_
    SGTYPE_
    SGTYPE_VAL_
    BA_DEF_SGTYPE_
    BA_SGTYPE_
    SIG_TYPE_REF_
    VAL_TABLE_
    SIG_GROUP_
    SIG_VALTYPE_
    SIGTYPE_VALTYPE_
    BO_TX_BU_
    BA_DEF_REL_
    BA_REL_
    BA_DEF_DEF_REL_
    BU_SG_REL_
    BU_EV_REL_
    BU_BO_REL_
    SG_MUL_VAL_

BS_:

BU_: XXX
    """)

  for k in range(N_OBJECTS):
    a = BASE_ADDR + 3 * k
    parts.append(f"""
BO_ {a} RADAR_TRACK_{a:x}: 8 RADAR
 SG_ LONG_DIST : 7|13@0+ (0.05,0) [0|409.55] "m" XXX
 SG_ MOTION_CLASS : 10|3@0+ (1,0) [0|7] "" XXX
 SG_ LAT_DIST : 23|12@0+ (0.05,-102.4) [-102.4|102.35] "m" XXX
 SG_ NEW_SIGNAL_1 : 27|4@0+ (1,0) [0|15] "" XXX
 SG_ ABS_SPEED : 39|12@0+ (0.05,-100) [-100|104.75] "m/s" XXX
 SG_ MSG_COUNTER : 43|2@0+ (1,0) [0|3] "" XXX
 SG_ REL_LAT_SPEED : 41|10@0+ (0.05,-25) [-25|26.15] "m/s" XXX
 SG_ TRACK_ID : 62|6@0+ (1,0) [0|63] "" XXX

BO_ {a + 1} RADAR_TRACK_B_{a + 1:x}: 8 RADAR
 SG_ MSG_COUNTER : 7|2@0+ (1,0) [0|3] "" XXX
 SG_ NEW_SIGNAL_2 : 5|1@0+ (1,0) [0|1] "" XXX
 SG_ RIGHT_EDGE_ANGLE : 4|13@0+ (1,0) [0|8191] "" XXX
 SG_ LEFT_EDGE_ANGLE : 23|13@0+ (1,0) [0|8191] "" XXX
 SG_ NEW_SIGNAL_3 : 26|3@0+ (1,0) [0|7] "" XXX
 SG_ ORIENTATION_ANGLE : 39|12@0+ (1,0) [0|4095] "" XXX
 SG_ NEW_SIGNAL_5 : 43|4@0+ (1,0) [0|15] "" XXX
 SG_ ABS_ACCEL : 55|9@0- (0.0625,0) [-16|15.9375] "m/s^2" XXX
 SG_ TRACK_ID : 61|6@0+ (1,0) [0|63] "" XXX

BO_ {a + 2} RADAR_TRACK_C_{a + 2:x}: 8 RADAR
 SG_ MSG_COUNTER : 7|2@0+ (1,0) [0|3] "" XXX
 SG_ LANE : 5|3@0+ (1,0) [0|7] "" XXX
 SG_ OBJECT_CLASS : 2|3@0+ (1,0) [0|7] "" XXX
 SG_ NEW_SIGNAL_8 : 15|6@0+ (1,0) [0|63] "" XXX
 SG_ WIDTH : 22|6@0+ (0.05,0) [0|3.15] "m" XXX
 SG_ CYCLE_COUNTER : 31|8@0+ (1,0) [0|255] "" XXX
 SG_ AGE : 39|11@0+ (1,0) [0|2047] "" XXX
 SG_ TRACK_ID : 43|6@0+ (1,0) [0|63] "" XXX
 SG_ NEW_SIGNAL_10 : 51|4@0+ (1,0) [0|15] "" XXX
 SG_ NEW_SIGNAL_11 : 63|6@0+ (1,0) [0|63] "" XXX

VAL_ {a} MOTION_CLASS 5 "STATIONARY" ;
VAL_ {a + 2} LANE 0 "NONE" 1 "EGO" 2 "LEFT" 3 "RIGHT" 4 "SECOND_LEFT" 5 "SECOND_RIGHT" ;
    """)

    parts.append(f'CM_ BO_ {a} "{RADAR_238_255_MESSAGE_COMMENT}";\n')
    parts.extend(f'CM_ SG_ {a} {signal} "{comment}";\n' for signal, comment in RADAR_238_255_SIGNAL_COMMENTS)
    parts.extend(f'CM_ SG_ {a + 1} {signal} "{comment}";\n' for signal, comment in RADAR_238_255_B_SIGNAL_COMMENTS)
    parts.extend(f'CM_ SG_ {a + 2} {signal} "{comment}";\n' for signal, comment in RADAR_238_255_C_SIGNAL_COMMENTS)

  return {"hyundai_radar_238_255.dbc": "".join(parts)}
