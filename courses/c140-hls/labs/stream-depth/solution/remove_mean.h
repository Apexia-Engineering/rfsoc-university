// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// remove_mean: take the mean of each block of 64 samples off that block. RFSoC University,
// 140 module 5 (reference answer).
#ifndef REMOVE_MEAN_H
#define REMOVE_MEAN_H

#include <ap_int.h>
#include <hls_stream.h>

const int BLOCK = 64;
typedef ap_int<16> sample_t;
typedef ap_int<17> diff_t;      // a sample minus a mean needs one bit more

// The mean of a block is known only when its last sample has gone into `average`. By then the
// whole block waits in this stream: 64 samples, or the design stops for good. The input never
// has to wait if there is about one more place for each clock `average` needs to finish. 128 leaves
// room for 64 such clocks, so nobody has to count them.
const int LATE_DEPTH = 128;

void split(hls::stream<sample_t>& in, hls::stream<sample_t>& early, hls::stream<sample_t>& late, int blocks);
void average(hls::stream<sample_t>& early, hls::stream<sample_t>& mean, int blocks);
void subtract(hls::stream<sample_t>& late, hls::stream<sample_t>& mean, hls::stream<diff_t>& out, int blocks);

void remove_mean(hls::stream<sample_t>& in, hls::stream<diff_t>& out, int blocks);

#endif
