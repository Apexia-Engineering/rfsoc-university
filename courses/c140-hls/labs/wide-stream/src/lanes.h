// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What is different with eight samples per clock: who is oldest, and what the phase of each lane is.
//
// Your turn. Both functions compile, and with the oscillator at 0 Hz a slow signal even comes out
// right. Look at what the tests say about a fast one:
//   1. lane 0 is the oldest sample and sits in the lowest 16 bits
//   2. lane k is k samples later than lane 0, and the next word starts 8 samples later
#ifndef C140_LANES_H
#define C140_LANES_H

#include "wide.h"

// Words to samples: x[0] is the oldest.
inline void unpack(word_t wi, word_t wq, iq_t x[LANES]) {
#pragma HLS inline
  for (int k = 0; k < LANES; k++) {
#pragma HLS unroll
    x[k].i.range() = wi.range(16 * (LANES - 1 - k) + 15, 16 * (LANES - 1 - k));  // (1)
    x[k].q.range() = wq.range(16 * (LANES - 1 - k) + 15, 16 * (LANES - 1 - k));
  }
}

// Eight values of one oscillator, for eight samples in a row.
inline void wide_nco(ap_uint<32> step, tone_t lo[LANES]) {
#pragma HLS inline
#ifdef __SYNTHESIS__
  osc_t cosine[LANES][TABLE];                             // a memory has two ports, and every lane reads twice
#else
  static osc_t cosine[LANES][TABLE];
  static bool filled = false;
  if (!filled)
#endif
  for (int k = 0; k < LANES; k++) init_cosine(cosine[k]);
#ifndef __SYNTHESIS__
  filled = true;
#endif
#pragma HLS array_partition variable=cosine type=complete dim=1

  static ap_uint<32> phase = 0;                           // of lane 0
LANE:
  for (int k = 0; k < LANES; k++) {
#pragma HLS unroll
    const ap_uint<32> at = phase;                         // (2)
    const ap_uint<PHASE_BITS> a = at.range(31, 32 - PHASE_BITS);
    const ap_uint<PHASE_BITS> b = a - TABLE / 4;
    lo[k].cos = cosine[k][a];
    lo[k].sin = cosine[k][b];
  }
  phase += step;
}

#endif
