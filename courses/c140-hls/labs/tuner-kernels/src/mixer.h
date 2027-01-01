// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Multiply by exp(-j phase): what was at the oscillator's frequency lands on 0 Hz.
#ifndef C140_MIXER_H
#define C140_MIXER_H

#include "nco.h"

typedef ap_fixed<16, 1> sample_t;                         // from the converter, Q1.15
typedef ap_fixed<18, 2, AP_RND_CONV, AP_SAT> base_t;      // baseband, Q2.16: room for a turned corner sample
struct iq_t { sample_t i, q; };
struct base_iq_t { base_t i, q; };

inline base_iq_t mixer(iq_t x, tone_t lo) {
#pragma HLS pipeline II=1
  base_iq_t y;
  y.i = x.i * lo.cos + x.q * lo.sin;                      // exact sums, then one rounding each
  y.q = x.q * lo.cos - x.i * lo.sin;
  return y;
}

#endif
