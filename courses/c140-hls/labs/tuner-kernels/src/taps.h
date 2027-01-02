// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Written by tuner_model.py --taps. Do not edit. Taps 0 to 16 of 33; the rest mirror them.
#ifndef C140_TAPS_H
#define C140_TAPS_H

const int TAPS = 33;
const int HALF = 16;                                       // the middle tap
#define TAPS_LIST { \
  -38.0 / 131072, -126.0 / 131072, -186.0 / 131072, -60.0 / 131072, \
  356.0 / 131072, 929.0 / 131072, 1215.0 / 131072, 649.0 / 131072, \
  -1010.0 / 131072, -3224.0 / 131072, -4584.0 / 131072, -3320.0 / 131072, \
  1729.0 / 131072, 10196.0 / 131072, 19933.0 / 131072, 27725.0 / 131072, \
  30704.0 / 131072 }

#endif
