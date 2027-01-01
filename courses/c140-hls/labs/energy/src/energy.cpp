// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// energy: the sum of I*I + Q*Q over a block of 1024 samples.
#include "energy.h"

energy_t energy(const sample_t i_in[N], const sample_t q_in[N]) {
  energy_t sum = 0;
SAMPLES:
  for (int n = 0; n < N; n++) {
#pragma HLS PIPELINE II=1
    sum += i_in[n] * i_in[n] + q_in[n] * q_in[n];
  }
  return sum;
}
