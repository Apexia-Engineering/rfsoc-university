// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#ifndef C140_TONE_SOURCE_H
#define C140_TONE_SOURCE_H

#include <hls_stream.h>

#include "../../tuner-kernels/src/nco.h"

// A signal for the RF-DAC, one complex sample per clock: I in the low half of the word, Q in the high.
// The DAC takes a word on every clock and never looks at TVALID, so this kernel must never pause.
// level   what I and Q are worth at full swing: int(gain * 0x7FFF), as in AMD's base overlay
// step    0: a constant, so the DAC's own oscillator makes one tone at its frequency
//         else the constant swings as a cosine of step / 2^32 x 307.2 MHz. A cosine is two tones,
//         so the DAC sends one on each side of its frequency, each half as large
void tone_source(hls::stream<ap_uint<32> >& m_axis, ap_int<16> level, ap_uint<32> step);

#endif
