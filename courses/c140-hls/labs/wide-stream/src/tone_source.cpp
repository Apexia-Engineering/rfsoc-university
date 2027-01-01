// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "tone_source.h"

void tone_source(hls::stream<ap_uint<32> >& m_axis, ap_int<16> level, ap_uint<32> step) {
#pragma HLS INTERFACE mode=axis port=m_axis
#pragma HLS INTERFACE mode=ap_none port=level
#pragma HLS INTERFACE mode=ap_none port=step
#pragma HLS INTERFACE mode=ap_ctrl_none port=return
#pragma HLS pipeline II=1
  ap_fixed<16, 1> a;
  a.range() = level;
  const ap_fixed<16, 1, AP_RND_CONV, AP_SAT> y = a * nco(step).cos;
  ap_uint<32> word;
  word.range(15, 0) = y.range();
  word.range(31, 16) = y.range();
  m_axis.write(word);
}
