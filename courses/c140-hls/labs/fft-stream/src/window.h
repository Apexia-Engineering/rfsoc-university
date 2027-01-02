// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The Hann window in front of the FFT: Q1.15 samples times Q0.16 weights, rounded once.
#ifndef C140_WINDOW_H
#define C140_WINDOW_H

#include "fft_stream.h"

typedef ap_fixed<16, 1> sample_t;                         // I or Q as the converter sends it, Q1.15
typedef ap_ufixed<16, 0, AP_RND, AP_SAT> weight_t;        // Q0.16: 1.0 does not fit, so it is held at 65535/65536

struct iq_t { sample_t i, q; };

// Periodic Hann: w[n] = 0.5 - 0.5 cos(2 pi n / N)
template <int N>
void init_hann(weight_t w[N]) {
  for (int n = 0; n < N; n++) w[n] = 0.5 - 0.5 * std::cos(2.0 * 3.14159265358979323846 * n / N);
}

template <int N>
void window(hls::stream<iq_t>& in, hls::stream<cdata_t>& out, log2_t avg_log2) {
  const count_t count = count_t(N) << avg_log2;
  weight_t w[N];
  init_hann<N>(w);
WINDOW:
  for (count_t i = 0; i < count; i++) {
#pragma HLS pipeline II=1
#pragma HLS loop_tripcount min=N max=N
    const iq_t x = in.read();
    const weight_t weight = w[i & (N - 1)];
    cdata_t y;
    y.re = x.i * weight;                                  // Q1.31 to Q2.22, half to even
    y.im = x.q * weight;
    out.write(y);
  }
}

#endif
