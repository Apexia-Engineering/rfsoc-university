// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The Tier 1 capstone in HLS: 307.2 MSPS of I and Q in, the mean of 2^avg_log2 power spectra out.
// Bit for bit the capstone's golden model. One call is one run.
#ifndef C140_SPECTRUM_HLS_H
#define C140_SPECTRUM_HLS_H

#include "../../fft-stream/src/fft_stream.h"
#include "../../fft-stream/src/window.h"

const int LOG2N = 12;
const int N = 1 << LOG2N;
const ap_uint<32> ID_VALUE = 0x53504543;                  // "SPEC"

// Samples thrown away at the start of a run. While the kernel rests, the converter keeps sending,
// and the input register holds the last samples that fitted: old ones. This must be more than
// everything that can wait between the converter and the kernel.
const int STALE = 64;

typedef ap_uint<48> power_t;                              // |X|^2, 44 fraction bits
typedef ap_uint<64> average_t;                            // mean power, Q48.16

const int SEEN_OVERFLOW = 0;                              // bits of `seen`
const int SEEN_GAP = 1;

// s_axis_i, s_axis_q   the two streams of one RF-ADC: real parts and imaginary parts
// avg_log2             k: average 2^k frames, 0 to 16. Larger numbers count as 16
// clear                1: forget the sticky bits, FRAMES and PEAK_BIN, take no samples, return
// power                4096 words, bin 0 first
// id, seen, frames, peak_bin    written when the call ends
void spectrum_hls(hls::stream<sample_t>& s_axis_i, hls::stream<sample_t>& s_axis_q, log2_t avg_log2, ap_uint<1> clear,
                  average_t power[N], ap_uint<32>& id, ap_uint<32>& seen, ap_uint<32>& frames, ap_uint<32>& peak_bin);

#endif
