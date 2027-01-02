// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gain: one packet in, one packet out, each sample times g. The ports this makes:
//   in, out    AXI4-Stream, 32 bits of TDATA, with TKEEP, TSTRB and TLAST
//   g, return  one AXI4-Lite port: g at offset 0x10, start and done at offset 0x00
//
// The arithmetic is finished. The packet that leaves is not: see "Your turn".
#include "gain.h"

// A Q1.15 sample times a Q2.14 gain, rounded half up, clamped to 16 bits.
static sample_t scale(sample_t x, gain_t g) {
#pragma HLS INLINE
  ap_int<33> p = x * g + (1 << 13);
  ap_int<19> y = p >> 14;
  if (y > 32767) return 32767;
  if (y < -32768) return -32768;
  return y;
}

void gain(hls::stream<beat_t>& in, hls::stream<beat_t>& out, gain_t g) {
#pragma HLS INTERFACE mode=axis port=in
#pragma HLS INTERFACE mode=axis port=out
#pragma HLS INTERFACE mode=s_axilite port=g
#pragma HLS INTERFACE mode=s_axilite port=return
  bool last = false;
BEATS:
  do {
#pragma HLS PIPELINE II=1
#pragma HLS LOOP_TRIPCOUNT min=1024 max=1024
    beat_t b = in.read();
    sample_t i = b.data.range(15, 0);
    sample_t q = b.data.range(31, 16);

    beat_t r;
    r.data.range(15, 0) = scale(i, g);
    r.data.range(31, 16) = scale(q, g);
    r.keep = 0;   // Your turn: which bytes of this beat count?
    r.strb = 0;   //            the same answer as keep
    r.last = 0;   //            how does the block downstream learn where the packet ends?
    out.write(r);

    last = b.last;
  } while (!last);
}
