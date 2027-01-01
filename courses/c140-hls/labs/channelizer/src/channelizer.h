// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Sixteen channels of 19.2 MHz from one 307.2 MSPS stream: one sample in, one channel output
// out, on every clock. Filter bank, 16-point FFT, and a buffer that sorts the channels.
#ifndef C140_CHANNELIZER_H
#define C140_CHANNELIZER_H

#include "../../fft-stream/src/fft_stream.h"
#include "prototype.h"

typedef ap_fixed<16, 1> sample_t;                         // I or Q, Q1.15
struct iq_t { sample_t i, q; };
typedef ap_fixed<18, 1> tap_t;                            // Q1.17
typedef ap_fixed<37, 5> sum_t;                            // 8 products of 16 x 18 bits: 34 bits and 3 more

// Takes 16 * 2^frames_log2 samples, gives as many channel outputs: channel 0 to 15 of the first
// frame, then of the next. Filter memories keep their contents from call to call.
void channelizer(hls::stream<iq_t>& samples, hls::stream<cdata_t>& channels, log2_t frames_log2);

#endif
