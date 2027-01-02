// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for the four sums and the histogram.
#include <cmath>
#include <cstdio>

#include "sums.h"

int main() {
  static float x[N];
  static ap_int<16> k[N];
  double exact = 0;
  long whole = 0;
  unsigned seed = 1;
  for (int n = 0; n < N; n++) {
    seed = seed * 1103515245u + 12345u;
    int v = int(seed >> 16 & 0x7FFF) - 16384;
    x[n] = float(v) * 1e-3f;
    k[n] = v;
    exact += double(x[n]);
    whole += v;
  }
  float plain = sum_plain(x), lanes = sum_lanes(x);
  std::printf("float, in order         %.6f\n", plain);
  std::printf("float, four part sums   %.6f\n", lanes);
  std::printf("double, in order        %.6f\n", exact);
  long a = (long)sum_int(k), b = (long)sum_int4(k);
  std::printf("integer, in order       %ld\ninteger, four at a time %ld\n", a, b);

  static ap_uint<8> s[SAMPLES];
  static ap_uint<13> count[BINS];
  for (int n = 0; n < SAMPLES; n++) s[n] = int(std::lround(128 + 100 * std::sin(2 * M_PI * 3 * n / SAMPLES)));
  histogram(s, count);
  long total = 0;
  for (int i = 0; i < BINS; i++) total += (long)count[i];
  std::printf("histogram of a slow sine: %ld counts for %d samples\n", total, SAMPLES);

  int failures = 0;
  // Floating point: the two orders differ in the last digits, so compare within a margin.
  failures += std::fabs(plain - exact) > 1e-3 || std::fabs(lanes - exact) > 1e-3;
  failures += a != whole || b != whole;
  failures += total != SAMPLES;
  std::printf("%d failure(s)\n", failures);
  return failures != 0;
}
