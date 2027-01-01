// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The 31-tap filter in C, as a first port usually looks: one loop over the
// samples, one over the taps, the same integers as the golden model.
// x points at the first new sample and must have N_TAPS - 1 samples before it.
// RFSoC University, F8 module 7.
#include <stddef.h>
#include <stdint.h>

#define N_TAPS 31
#define SHIFT 17

static inline int16_t round_and_clamp(int64_t acc) {
  int64_t v = (acc + (1 << (SHIFT - 1))) >> SHIFT;
  return (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
}

// The worst case of the sum needs 34 bits, so the sum is 64 bits wide.
void fir_i64(const int16_t *x, const int16_t *h, int16_t *y, size_t n) {
  for (size_t i = 0; i < n; i++) {
    int64_t acc = 0;
    for (int k = 0; k < N_TAPS; k++) acc += (int32_t)h[k] * x[(ptrdiff_t)i - k];
    y[i] = round_and_clamp(acc);
  }
}

// The same with a 32-bit sum. Compilers can do eight or sixteen of these at
// once, so it is faster. It is also wrong on loud input: the sum wraps.
// (The additions are done as unsigned, because signed overflow is undefined in C.)
void fir_i32(const int16_t *x, const int16_t *h, int16_t *y, size_t n) {
  for (size_t i = 0; i < n; i++) {
    uint32_t acc = 0;
    for (int k = 0; k < N_TAPS; k++) acc += (uint32_t)((int32_t)h[k] * x[(ptrdiff_t)i - k]);
    y[i] = round_and_clamp((int32_t)acc);
  }
}
