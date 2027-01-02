// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "fft_average.h"

void fft_average(hls::stream<iq_t>& samples, hls::stream<average_t>& spectrum, log2_t avg_log2) {
#pragma HLS INTERFACE mode=axis port=samples
#pragma HLS INTERFACE mode=axis port=spectrum
#pragma HLS INTERFACE mode=s_axilite port=avg_log2
#pragma HLS INTERFACE mode=s_axilite port=return
#pragma HLS dataflow
  hls::stream<cdata_t> windowed("windowed"), bins("bins");
  window<N>(samples, windowed, avg_log2);
  fft4096(windowed, bins, avg_log2);
  average<LOG2N>(bins, spectrum, avg_log2);
}
