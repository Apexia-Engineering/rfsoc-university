// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A symmetric low-pass filter, one sample in and one out per call (reference answer).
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

SHIFT:
  for (int k = TAPS - 1; k > 0; k--) line[k] = line[k - 1];  // oldest first, or one sample fills them all
  line[0] = x;

  sum_t i = tap[HALF] * line[HALF].i;
  sum_t q = tap[HALF] * line[HALF].q;
PAIRS:
  for (int k = 0; k < HALF; k++) {                        // equal taps share a multiplier
    const pair_t pi = line[k].i + line[TAPS - 1 - k].i;
    const pair_t pq = line[k].q + line[TAPS - 1 - k].q;
    i += tap[k] * pi;
    q += tap[k] * pq;
  }

  base_iq_t y;
  y.i = i;                                                // one rounding, at the very end
  y.q = q;
  return y;
}

#endif
