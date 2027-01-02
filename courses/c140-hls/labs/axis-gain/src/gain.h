// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gain: scale a stream of I/Q samples by a number the processor sets. RFSoC University, 140 module 3.
#ifndef GAIN_H
#define GAIN_H

#include <ap_axi_sdata.h>
#include <ap_int.h>
#include <hls_stream.h>

typedef ap_int<16> sample_t;            // Q1.15
typedef ap_int<16> gain_t;              // Q2.14: 16384 is a gain of 1, the largest is just under 2
typedef ap_axiu<32, 0, 0, 0> beat_t;    // one I/Q pair: I in bits 15 to 0, Q in bits 31 to 16

void gain(hls::stream<beat_t>& in, hls::stream<beat_t>& out, gain_t g);

#endif
