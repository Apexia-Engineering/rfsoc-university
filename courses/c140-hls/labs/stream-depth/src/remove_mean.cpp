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

void average(hls::stream<sample_t>& early, hls::stream<sample_t>& mean, int blocks) {
BLOCKS:
  for (int b = 0; b < blocks; b++) {
#pragma HLS LOOP_TRIPCOUNT min=4 max=4
    ap_int<22> sum = 0;  // 64 samples of 16 bits
  ADD:
    for (int n = 0; n < BLOCK; n++) {
#pragma HLS PIPELINE II=1
      sum += early.read();
    }
    mean.write((sum + BLOCK / 2) >> 6);  // divide by 64, rounded half up
  }
}

void subtract(hls::stream<sample_t>& late, hls::stream<sample_t>& mean, hls::stream<diff_t>& out, int blocks) {
BLOCKS:
  for (int b = 0; b < blocks; b++) {
#pragma HLS LOOP_TRIPCOUNT min=4 max=4
    sample_t m = mean.read();
  SUB:
    for (int n = 0; n < BLOCK; n++) {
#pragma HLS PIPELINE II=1
      out.write(late.read() - m);
    }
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
