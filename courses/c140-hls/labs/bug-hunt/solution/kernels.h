// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The reference answer.
#ifndef C140_KERNELS_H
#define C140_KERNELS_H

#include <ap_fixed.h>
#include <ap_int.h>

typedef ap_fixed<16, 1> sample_t;                         // Q1.15

// 1. Half the level: y = x / 2, and nothing else.
inline sample_t half(sample_t x) {
#pragma HLS pipeline II=1
  return ap_fixed<16, 1, AP_RND_CONV, AP_SAT>(x * sample_t(0.5));  // the default, AP_TRN, always rounds down
}

// 2. The mean of the 16 samples of this block. Blocks have nothing to do with each other.
inline sample_t block_mean(const sample_t x[16]) {
  ap_fixed<20, 5> sum = 0;                                // not static: a static keeps the last block's sum
  for (int n = 0; n < 16; n++) {
#pragma HLS pipeline II=1
    sum += x[n];
  }
  return ap_fixed<16, 1, AP_RND_CONV, AP_SAT>(sum / 16);
}

// 3. |x|^2 of a complex sample, as an integer, ready for a 40-bit accumulator.
inline ap_uint<40> magnitude(ap_int<16> i, ap_int<16> q) {
#pragma HLS pipeline II=1
  return i * i + q * q;                                   // ap_int grows by itself. An int does not hold 2^31
}

// 4. The largest step between two neighbours in a block of 64.
inline ap_uint<17> largest_step(const ap_int<16> x[64]) {
  ap_uint<17> best = 0;
  for (int n = 0; n < 63; n++) {                          // 64 samples have 63 steps
#pragma HLS pipeline II=1
    const ap_int<17> d = x[n + 1] - x[n];
    const ap_uint<17> size = d < 0 ? ap_uint<17>(-d) : ap_uint<17>(d);
    if (size > best) best = size;
  }
  return best;
}

#endif
