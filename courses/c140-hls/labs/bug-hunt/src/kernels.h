// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Your turn. Each kernel passes tb/tb_shipped.cpp, and each has one fault that a real signal will find.
// The tests tell you what goes wrong, not why. No fix needs more than two lines.
#ifndef C140_KERNELS_H
#define C140_KERNELS_H

#include <ap_fixed.h>
#include <ap_int.h>

typedef ap_fixed<16, 1> sample_t;                         // Q1.15

// 1. Half the level: y = x / 2, and nothing else.
inline sample_t half(sample_t x) {
#pragma HLS pipeline II=1
  return x * sample_t(0.5);
}

// 2. The mean of the 16 samples of this block. Blocks have nothing to do with each other.
inline sample_t block_mean(const sample_t x[16]) {
  static ap_fixed<20, 5> sum = 0;
  for (int n = 0; n < 16; n++) {
#pragma HLS pipeline II=1
    sum += x[n];
  }
  return ap_fixed<16, 1, AP_RND_CONV, AP_SAT>(sum / 16);
}

// 3. |x|^2 of a complex sample, as an integer, ready for a 40-bit accumulator.
inline ap_uint<40> magnitude(ap_int<16> i, ap_int<16> q) {
#pragma HLS pipeline II=1
  const int power = int(i) * int(i) + int(q) * int(q);
  return power;
}

// 4. The largest step between two neighbours in a block of 64.
inline ap_uint<17> largest_step(const ap_int<16> x[64]) {
  ap_uint<17> best = 0;
  for (int n = 0; n < 64; n++) {
#pragma HLS pipeline II=1
    const ap_int<17> d = x[n + 1] - x[n];
    const ap_uint<17> size = d < 0 ? ap_uint<17>(-d) : ap_uint<17>(d);
    if (size > best) best = size;
  }
  return best;
}

#endif
