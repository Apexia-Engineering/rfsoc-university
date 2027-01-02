// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#ifndef C140_TUNER_H
#define C140_TUNER_H

#include <hls_stream.h>

#include "fir.h"
#include "mixer.h"
#include "nco.h"

// One sample in, one out. `step` is the oscillator's frequency: step / 2^32 of the sample rate.
void tuner(hls::stream<iq_t>& in, hls::stream<base_iq_t>& out, ap_uint<32> step);

#endif
