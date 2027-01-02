// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two kernels whose behaviour is decided by the types in types.h, not by the code here.
#include "types.h"

out_t round_sat(in_t x) {
#pragma HLS PIPELINE II=1
  return x;  // rounding and overflow happen in this assignment, by the rules of out_t
}

result_t dot(const sample_t x[TAPS], const coef_t h[TAPS]) {
  acc_t acc = 0;
MAC:
  for (int k = 0; k < TAPS; k++) {
#pragma HLS PIPELINE II=1
    acc += x[k] * h[k];  // the product and the sum are exact; storing into acc may not be
  }
  return acc;
}
