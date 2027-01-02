// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#ifndef C140_FFT_AVERAGE_H
#define C140_FFT_AVERAGE_H

#include "average.h"
#include "fft_stream.h"
#include "window.h"

const int LOG2N = 12;
const int N = 1 << LOG2N;

// Window, 4096-point FFT, |X|^2, mean of 2^avg_log2 frames. Takes 4096 * 2^avg_log2 samples,
// gives 4096 words, bin 0 first.
void fft_average(hls::stream<iq_t>& samples, hls::stream<average_t>& spectrum, log2_t avg_log2);

#endif
