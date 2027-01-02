// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A symmetric low-pass filter, one sample in and one out per call.
//
// Your turn. TAPS is odd and the taps are symmetric: tap k and tap TAPS - 1 - k are equal, so
// only HALF + 1 of them are stored, the middle one last. The types below are wide enough.
//   1. shift the delay line by one place and put x in front
//   2. add the two samples that share a tap first, then multiply (that is the DSP slice's pre-adder)
//   3. sum the products exactly, and round once, when the result goes into y
#ifndef C140_FIR_H
#define C140_FIR_H

#include "mixer.h"
#include "taps.h"

typedef ap_fixed<18, 1> tap_t;                            // Q1.17
typedef ap_fixed<19, 3> pair_t;                           // the sum of two base_t
typedef ap_fixed<42, 9> sum_t;                            // 17 products of 19 x 18 bits: 37 bits and 5 more

inline base_iq_t fir(base_iq_t x) {
#pragma HLS pipeline II=1
  static const tap_t tap[HALF + 1] = TAPS_LIST;
  static base_iq_t line[TAPS];
#pragma HLS array_partition variable=tap type=complete
#pragma HLS array_partition variable=line type=complete

  line[0] = x;                                            // (1)

  sum_t i = tap[HALF] * line[HALF].i;                     // (2), (3)
  sum_t q = tap[HALF] * line[HALF].q;

  base_iq_t y;
  y.i = i;
  y.q = q;
  return y;
}

#endif
