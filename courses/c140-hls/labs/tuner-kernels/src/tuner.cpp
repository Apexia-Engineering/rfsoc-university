// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "tuner.h"

void tuner(hls::stream<iq_t>& in, hls::stream<base_iq_t>& out, ap_uint<32> step) {
#pragma HLS INTERFACE mode=axis port=in
#pragma HLS INTERFACE mode=axis port=out
#pragma HLS INTERFACE mode=ap_none port=step
#pragma HLS INTERFACE mode=ap_ctrl_none port=return
#pragma HLS pipeline II=1
  const iq_t x = in.read();
#ifdef FAULT_LATE_SINE
  // What a forgotten register does: the sine is the one of the sample before.
  static osc_t last = 0;
  tone_t lo = nco(step);
  const osc_t now = lo.sin;
  lo.sin = last;
  last = now;
#else
  const tone_t lo = nco(step);
#endif
  out.write(fir(mixer(x, lo)));
}
