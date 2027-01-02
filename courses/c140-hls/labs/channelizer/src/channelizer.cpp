// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "channelizer.h"

#include "filters.h"

void channelizer(hls::stream<iq_t>& samples, hls::stream<cdata_t>& channels, log2_t frames_log2) {
#pragma HLS INTERFACE mode=axis port=samples
#pragma HLS INTERFACE mode=axis port=channels
#pragma HLS INTERFACE mode=s_axilite port=frames_log2
#pragma HLS INTERFACE mode=s_axilite port=return
#pragma HLS dataflow
  hls::stream<cdata_t> filtered("filtered"), s1("s1"), s2("s2"), s3("s3"), bins("bins");
  filter_bank(samples, filtered, frames_log2);
  fft_stage<M, 16>(filtered, s1, frames_log2);
  fft_stage<M, 8>(s1, s2, frames_log2);
  fft_stage<M, 4>(s2, s3, frames_log2);
  fft_stage<M, 2>(s3, bins, frames_log2);
  sort(bins, channels, frames_log2);
}
