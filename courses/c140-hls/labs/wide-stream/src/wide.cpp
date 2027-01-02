// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "wide.h"

#include "lanes.h"

typedef ap_fixed<18, 1> tap_t;                            // Q1.17
typedef ap_fixed<19, 3> pair_t;                           // the sum of two base_t
typedef ap_fixed<42, 9> sum_t;                            // 32 products of 19 x 18 bits: 37 bits and 5 more

// 64 taps, and one output for every eight inputs. The window slides by eight samples per clock.
static base_iq_t decimate(const base_iq_t x[LANES]) {
#pragma HLS inline
  static const tap_t tap[WIDE_TAPS / 2] = WIDE_TAPS_LIST;
  static base_iq_t line[WIDE_TAPS];                       // line[0] is the newest
#pragma HLS array_partition variable=tap type=complete
#pragma HLS array_partition variable=line type=complete
SLIDE:
  for (int n = WIDE_TAPS - 1; n >= LANES; n--) line[n] = line[n - LANES];
  for (int k = 0; k < LANES; k++) line[LANES - 1 - k] = x[k];

  sum_t i = 0, q = 0;
PAIRS:
  for (int n = 0; n < WIDE_TAPS / 2; n++) {
    i += tap[n] * pair_t(line[n].i + line[WIDE_TAPS - 1 - n].i);
    q += tap[n] * pair_t(line[n].q + line[WIDE_TAPS - 1 - n].q);
  }
  base_iq_t y;
  y.i = i;
  y.q = q;
  return y;
}

void wide_tuner(hls::stream<word_t>& s_axis_i, hls::stream<word_t>& s_axis_q, hls::stream<base_iq_t>& out, ap_uint<32> step) {
#pragma HLS INTERFACE mode=axis port=s_axis_i
#pragma HLS INTERFACE mode=axis port=s_axis_q
#pragma HLS INTERFACE mode=axis port=out
#pragma HLS INTERFACE mode=ap_none port=step
#pragma HLS INTERFACE mode=ap_ctrl_none port=return
#pragma HLS pipeline II=1
  iq_t x[LANES];
  tone_t lo[LANES];
  base_iq_t y[LANES];
#pragma HLS array_partition variable=x type=complete
#pragma HLS array_partition variable=lo type=complete
#pragma HLS array_partition variable=y type=complete
  unpack(s_axis_i.read(), s_axis_q.read(), x);
  wide_nco(step, lo);
MIX:
  for (int k = 0; k < LANES; k++) y[k] = mixer(x[k], lo[k]);
  out.write(decimate(y));
}
