// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The kernel behind a plain C function, so that Python can call it (see csim.py).
#include <cstdint>

#include "spectrum_hls.h"

// iq: pairs of 16-bit words. outputs: id, seen, frames, peak_bin.
extern "C" void csim_spectrum(const int16_t* iq, long pairs, unsigned avg_log2, unsigned clear, uint64_t* power, uint32_t* outputs) {
  static average_t window[N];                             // the memory behind the register window
  hls::stream<sample_t> s_i("s_axis_i"), s_q("s_axis_q");
  for (long n = 0; n < pairs; n++) {
    sample_t i, q;
    i.range() = ap_int<16>(iq[2 * n]);
    q.range() = ap_int<16>(iq[2 * n + 1]);
    s_i.write(i);
    s_q.write(q);
  }
  ap_uint<32> id, seen, frames, peak;
  spectrum_hls(s_i, s_q, avg_log2, clear, window, id, seen, frames, peak);
  for (int k = 0; k < N; k++) power[k] = window[k].to_uint64();
  outputs[0] = id;
  outputs[1] = seen;
  outputs[2] = frames;
  outputs[3] = peak;
}
