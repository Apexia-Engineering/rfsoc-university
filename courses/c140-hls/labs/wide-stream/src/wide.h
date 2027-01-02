// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A tuner for eight complex samples per clock: the two 128-bit streams of an RF-ADC that decimates
// by 2, mixed with one oscillator, filtered, and decimated by 8 to one complex sample per clock.
#ifndef C140_WIDE_H
#define C140_WIDE_H

#include <ap_fixed.h>
#include <ap_int.h>
#include <hls_stream.h>

#include "../../tuner-kernels/src/mixer.h"
#include "wide_taps.h"

const int LANES = 8;
typedef ap_uint<16 * LANES> word_t;                       // one AXI4-Stream word: lane 0 in bits 15:0

// One call is one clock. `step` is the oscillator's frequency: step / 2^32 of 2457.6 MHz.
void wide_tuner(hls::stream<word_t>& s_axis_i, hls::stream<word_t>& s_axis_q, hls::stream<base_iq_t>& out, ap_uint<32> step);

#endif
