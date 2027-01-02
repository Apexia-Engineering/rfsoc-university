// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Power and average: |X|^2 of every bin, averaged over 2^avg_log2 frames.
//
// Your turn. This version compiles, and with one frame of a quiet signal it even looks
// plausible. Four things are missing. Run the tests, read what they say, fix one at a time:
//   1. the sum needs more bits than one power
//   2. bins arrive in bit-reversed order and must leave in natural order
//   3. the first frame of a call must not add to what the last call left behind
//   4. the result is a mean in units of 2^-16, so shift each power left by 16 - avg_log2
#ifndef C140_AVERAGE_H
#define C140_AVERAGE_H

#include "fft_stream.h"

typedef ap_uint<48> power_t;                              // re*re + im*im, 44 fraction bits
typedef ap_uint<48> average_t;                            // (1)

// Exact: two squares of Q2.22 have 44 fraction bits, and their sum is at most 2^47.
inline power_t power(cdata_t x) {
#pragma HLS inline
  const ap_fixed<49, 5> p = x.re * x.re + x.im * x.im;
  return p.range(47, 0);
}

template <int LOG2N>
void average(hls::stream<cdata_t>& in, hls::stream<average_t>& out, log2_t avg_log2) {
  const int N = 1 << LOG2N;
  const ap_uint<17> frames = ap_uint<17>(1) << avg_log2;
  static average_t acc[N];

FRAMES:
  for (ap_uint<17> f = 0; f < frames; f++) {
#pragma HLS loop_tripcount min=1 max=1
  BINS:
    for (int n = 0; n < N; n++) {
#pragma HLS pipeline II=1
      // One loop in the hardware, not two. Vitis HLS flattens a nest like this by itself if it can.
      // If it does not, the pipeline drains after every frame, and the samples of those clocks are lost.
#pragma HLS loop_flatten
#pragma HLS dependence variable=acc type=inter distance=N true
      ap_uint<LOG2N> bin = n;                             // (2)
      const average_t p = power(in.read());
      const average_t old = acc[bin];                     // (3)
      acc[bin] = old + p;                                 // (4)
    }
  }

RESULT:
  for (int n = 0; n < N; n++) {
#pragma HLS pipeline II=1
    out.write(acc[n]);
  }
}

#endif
