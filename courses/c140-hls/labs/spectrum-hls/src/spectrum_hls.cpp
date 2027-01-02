// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "spectrum_hls.h"

#include "take.h"

// |X|^2, averaged in place. The last frame goes to the register window as it is finished, so
// the result needs no extra pass. Bins arrive in bit-reversed order; each goes to its own address.
static void accumulate(hls::stream<cdata_t>& bins, average_t power[N], log2_t avg_log2, ap_uint<16>& peak) {
  const ap_uint<17> frames = ap_uint<17>(1) << avg_log2;
  static average_t acc[N];
  average_t best = 0;
  ap_uint<LOG2N> best_bin = 0;

FRAMES:
  for (ap_uint<17> f = 0; f < frames; f++) {
#pragma HLS loop_tripcount min=1 max=1
  BINS:
    for (int n = 0; n < N; n++) {
#pragma HLS pipeline II=1
      // One loop in the hardware, not two. Vitis HLS flattens a nest like this by itself if it can.
      // If it does not, the pipeline drains after every frame, and the samples of those clocks are lost.
#pragma HLS loop_flatten
#pragma HLS dependence variable=acc type=inter distance=N true
      ap_uint<LOG2N> bin = n;
      bin.reverse();
      const cdata_t x = bins.read();
      const ap_fixed<49, 5> p = x.re * x.re + x.im * x.im;
      const average_t scaled = average_t(power_t(p.range(47, 0))) << (16 - avg_log2);
      const average_t old = (f == 0) ? average_t(0) : acc[bin];
      const average_t sum = old + scaled;
      acc[bin] = sum;
      if (f == frames - 1) {
        power[bin] = sum;
        if (sum > best || (sum == best && bin < best_bin)) {
          best = sum;
          best_bin = bin;
        }
      }
    }
  }
  peak = best_bin;
}

// One run. Every process handles 4096 * 2^avg_log2 samples in one loop, so all of them work at
// the same time and the converter never has to wait.
static void run(hls::stream<sample_t>& s_axis_i, hls::stream<sample_t>& s_axis_q, log2_t avg_log2, average_t power[N],
                ap_uint<2>& seen, ap_uint<16>& peak) {
#pragma HLS dataflow
  hls::stream<iq_t> samples("samples");
  hls::stream<cdata_t> windowed("windowed"), bins("bins");
  take(s_axis_i, s_axis_q, samples, avg_log2, seen);
  window<N>(samples, windowed, avg_log2);
  fft4096(windowed, bins, avg_log2);
  accumulate(bins, power, avg_log2, peak);
}

void spectrum_hls(hls::stream<sample_t>& s_axis_i, hls::stream<sample_t>& s_axis_q, log2_t avg_log2, ap_uint<1> clear,
                  average_t power[N], ap_uint<32>& id, ap_uint<32>& seen, ap_uint<32>& frames, ap_uint<32>& peak_bin) {
#pragma HLS INTERFACE mode=axis port=s_axis_i
#pragma HLS INTERFACE mode=axis port=s_axis_q
#pragma HLS INTERFACE mode=s_axilite port=return
#pragma HLS INTERFACE mode=s_axilite port=avg_log2 offset=0x10
#pragma HLS INTERFACE mode=s_axilite port=clear offset=0x18
#pragma HLS INTERFACE mode=s_axilite port=id offset=0x20
#pragma HLS INTERFACE mode=s_axilite port=seen offset=0x30
#pragma HLS INTERFACE mode=s_axilite port=frames offset=0x40
#pragma HLS INTERFACE mode=s_axilite port=peak_bin offset=0x50
#pragma HLS INTERFACE mode=s_axilite port=power offset=0x8000

  static ap_uint<2> sticky = 0;                           // stays set from run to run
#pragma HLS reset variable=sticky

  ap_uint<2> now = 0;
  ap_uint<16> peak = 0;
  log2_t k = avg_log2;
  if (k > 16) k = 16;

  if (clear) {
    sticky = 0;
    frames = 0;
  } else {
    run(s_axis_i, s_axis_q, k, power, now, peak);
    sticky |= now;
    frames = ap_uint<32>(1) << k;
  }
  id = ID_VALUE;
  seen = sticky;
  peak_bin = peak;
}
