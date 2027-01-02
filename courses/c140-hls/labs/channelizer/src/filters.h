// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The filters and the sorting buffer.
//
// Your turn. This version compiles and finds a tone, and it is wrong in two ways:
//   1. which taps does the sample at place r of its frame need? It is M - 1 - r samples old when
//      the frame is complete, and tap l belongs to the sample of age l
//   2. the FFT sends channels in bit-reversed order; sort() must send 0, 1, 2 ... without a pause
#ifndef C140_FILTERS_H
#define C140_FILTERS_H

#include "channelizer.h"

// Sixteen filters of 8 taps that take turns on 8 multipliers per rail.
inline void filter_bank(hls::stream<iq_t>& in, hls::stream<cdata_t>& out, log2_t frames_log2) {
  const count_t count = count_t(M) << frames_log2;
  static const tap_t tap[P][M] = PROTOTYPE;
  static iq_t line[P - 1][M];                             // line[p][r]: the sample p + 1 frames back
#pragma HLS array_partition variable=tap type=complete dim=1
#pragma HLS array_partition variable=line type=complete dim=1

FILTER:
  for (count_t n = 0; n < count; n++) {
#pragma HLS pipeline II=1
#pragma HLS loop_tripcount min=M max=M
    // A place in the delay line comes round again after M turns.
#pragma HLS dependence variable=line type=inter distance=M true
    const int r = n & (M - 1);                            // place in the frame, in order of arrival
    iq_t x = in.read();
    sum_t i = 0, q = 0;
  TAPS:
    for (int p = 0; p < P; p++) {
#pragma HLS unroll
      const tap_t t = tap[p][r];                          // (1)
      i += t * x.i;
      q += t * x.q;
      if (p < P - 1) {                                    // pass the sample on to the next older tap
        const iq_t older = line[p][r];
        line[p][r] = x;
        x = older;
      }
    }
    cdata_t y;
    y.re = i;                                             // one rounding, to Q2.22
    y.im = q;
    out.write(y);
  }
}

inline void sort(hls::stream<cdata_t>& in, hls::stream<cdata_t>& out, log2_t frames_log2) {
  const count_t count = count_t(M) << frames_log2;
SORT:
  for (count_t n = 0; n < count; n++) {                   // (2)
#pragma HLS pipeline II=1
#pragma HLS loop_tripcount min=M max=M
    out.write(in.read());
  }
}

#endif
