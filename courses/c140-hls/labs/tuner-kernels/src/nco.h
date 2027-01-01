// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A numerically controlled oscillator: a 32-bit phase, and one table of a cosine.
// One call is one sample.
#ifndef C140_NCO_H
#define C140_NCO_H

#include <ap_fixed.h>
#include <ap_int.h>

#include <cmath>

#ifndef PHASE_BITS
#define PHASE_BITS 12                                     // the part of the phase that reaches the table
#endif

typedef ap_fixed<18, 2, AP_RND, AP_SAT> osc_t;            // Q2.16, so that 1.0 fits
struct tone_t { osc_t cos, sin; };

const int TABLE = 1 << PHASE_BITS;

// Constant values from a loop with no inputs: Vitis HLS turns the array into a ROM.
inline void init_cosine(osc_t table[TABLE]) {
  for (int k = 0; k < TABLE; k++) table[k] = std::cos(2.0 * 3.14159265358979323846 * k / TABLE);
}

inline tone_t nco(ap_uint<32> step) {
#pragma HLS pipeline II=1
#ifdef __SYNTHESIS__
  osc_t cosine[TABLE];
  init_cosine(cosine);
#else
  // The same table, but filled once and not on every call, or C simulation would crawl.
  static osc_t cosine[TABLE];
  static const bool filled = (init_cosine(cosine), true);
  (void)filled;
#endif
  static ap_uint<32> phase = 0;                           // one turn is 2^32, so it may wrap

  const ap_uint<PHASE_BITS> a = phase.range(31, 32 - PHASE_BITS);
  const ap_uint<PHASE_BITS> b = a - TABLE / 4;            // sin(x) is cos(x - a quarter turn)
  phase += step;

  tone_t y;
  y.cos = cosine[a];                                      // two reads of one table: both ports of the RAM
  y.sin = cosine[b];
  return y;
}

#endif
