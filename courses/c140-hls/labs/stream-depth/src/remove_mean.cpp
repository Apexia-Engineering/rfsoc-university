// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Three processes that run at the same time, joined by three streams:
//
//            early            mean
//     split -------> average -------> subtract ---> out
//          \------------------------/
//                    late
//
// The sample on `late` and the mean it needs start at the same place and meet again. Whenever
// two paths split and meet, the shorter one must be able to hold what the longer one delays.
//
// Each process is one loop over the whole run. A loop over blocks with a loop over samples inside
// gives the same values, but the inner pipeline would drain and fill again in every block, and no
// depth of any stream could win those clocks back.
#include "remove_mean.h"

void split(hls::stream<sample_t>& in, hls::stream<sample_t>& early, hls::stream<sample_t>& late, int blocks) {
SPLIT:
  for (int n = 0; n < blocks * BLOCK; n++) {
#pragma HLS PIPELINE II=1
#pragma HLS LOOP_TRIPCOUNT min=256 max=256
    sample_t x = in.read();
    early.write(x);
    late.write(x);
  }
}

// style=flp: the pipeline must finish a mean while it waits for the next sample. The default
// style, stp, stands still when `early` is empty, with the mean inside, and that sample may itself
// be waiting for the mean.
void average(hls::stream<sample_t>& early, hls::stream<sample_t>& mean, int blocks) {
  ap_int<22> sum = 0;  // 64 samples of 16 bits
ADD:
  for (int n = 0; n < blocks * BLOCK; n++) {
#pragma HLS PIPELINE II=1 style=flp
#pragma HLS LOOP_TRIPCOUNT min=256 max=256
    const int place = n & (BLOCK - 1);  // 0 to 63 within the block
    if (place == 0) sum = 0;
    sum += early.read();
    if (place == BLOCK - 1) mean.write((sum + BLOCK / 2) >> 6);  // divide by 64, rounded half up
  }
}

void subtract(hls::stream<sample_t>& late, hls::stream<sample_t>& mean, hls::stream<diff_t>& out, int blocks) {
  sample_t m = 0;
SUB:
  for (int n = 0; n < blocks * BLOCK; n++) {
#pragma HLS PIPELINE II=1
#pragma HLS LOOP_TRIPCOUNT min=256 max=256
    if ((n & (BLOCK - 1)) == 0) m = mean.read();  // a new block, a new mean
    out.write(late.read() - m);
  }
}

void remove_mean(hls::stream<sample_t>& in, hls::stream<diff_t>& out, int blocks) {
#pragma HLS INTERFACE mode=axis port=in
#pragma HLS INTERFACE mode=axis port=out
#pragma HLS INTERFACE mode=s_axilite port=blocks
#pragma HLS INTERFACE mode=s_axilite port=return
#pragma HLS DATAFLOW
  hls::stream<sample_t> early("early");
  hls::stream<sample_t, LATE_DEPTH> late("late");
  hls::stream<sample_t> mean("mean");
  split(in, early, late, blocks);
  average(early, mean, blocks);
  subtract(late, mean, out, blocks);
}
