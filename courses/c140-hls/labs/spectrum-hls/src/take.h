// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The front door: takes samples from the converter and notices when one is missing or clipped.
#ifndef C140_TAKE_H
#define C140_TAKE_H

#include "spectrum_hls.h"

// The RF-ADC fills the top 14 bits. All ones after a 0, or all zeros after a 1, is the end of its range.
inline bool at_rail(sample_t x) {
#pragma HLS inline
  const ap_uint<14> top = x.range(15, 2);
  return top == 0x1FFF || top == 0x2000;
}

// One turn of this loop is one clock, as long as it never stalls. That is what makes a turn
// without a sample mean something: the converter had nothing to give on that clock.
// PORT is hls::stream<sample_t> in the design. A test uses a port that runs dry on purpose.
template <class PORT>
void take(PORT& s_i, PORT& s_q, hls::stream<iq_t>& out, log2_t avg_log2, ap_uint<2>& seen) {
  const count_t total = STALE + (count_t(N) << avg_log2);
  bool overflow = false, gap = false;
  count_t got = 0;
TAKE:
  while (got < total) {
#pragma HLS pipeline II=1
#pragma HLS loop_tripcount min=STALE + N max=STALE + N
    iq_t x;
    if (s_i.read_nb(x.i)) {
      x.q = s_q.read();                                   // the converter sends both on the same clock
      if (got >= STALE) {
        overflow |= at_rail(x.i) || at_rail(x.q);
        out.write(x);
      }
      got++;
    } else if (got > STALE) {                             // waiting for the first sample is not a gap
      gap = true;
    }
  }
  // Both bits at once. Setting them one by one in `seen` would read the old value first, and so
  // turn an output of the dataflow region into an input as well.
  ap_uint<2> flags = 0;
  flags[SEEN_OVERFLOW] = overflow;
  flags[SEEN_GAP] = gap;
  seen = flags;
}

#endif
