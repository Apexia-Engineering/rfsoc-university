// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Power and average: |X|^2 of every bin, averaged over 2^avg_log2 frames (reference answer).
#ifndef C140_AVERAGE_H
#define C140_AVERAGE_H

#include "fft_stream.h"

typedef ap_uint<48> power_t;                              // re*re + im*im, 44 fraction bits
typedef ap_uint<64> average_t;                            // mean power, Q48.16: 48 bits and 16 more

// Exact: two squares of Q2.22 have 44 fraction bits, and their sum is at most 2^47.
inline power_t power(cdata_t x) {
#pragma HLS inline
  const ap_fixed<49, 5> p = x.re * x.re + x.im * x.im;
  return p.range(47, 0);
}

// Bins arrive in bit-reversed order and leave in natural order, bin 0 first.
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
      // A bin comes back after N turns. Until then nobody else touches its word.
#pragma HLS dependence variable=acc type=inter distance=N true
      ap_uint<LOG2N> bin = n;
      bin.reverse();
      const average_t p = power(in.read());
      const average_t old = (f == 0) ? average_t(0) : acc[bin];
      acc[bin] = old + (p << (16 - avg_log2));
    }
  }

RESULT:
  for (int n = 0; n < N; n++) {
#pragma HLS pipeline II=1
    out.write(acc[n]);
  }
}

#endif
