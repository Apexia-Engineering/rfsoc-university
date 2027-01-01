// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for round_sat and dot.
//   no argument      compare both kernels with 64-bit integer arithmetic
//   table            print round_sat for all 4096 inputs as integers, for the comparison with RTL
#include <cmath>
#include <cstdio>
#include <cstring>

#include "types.h"

// Divide by 2^bits, an exact half to the even neighbour. The same rule as F4's fx.py.
static long long round_even(long long n, int bits) {
  long long half = 1LL << (bits - 1);
  long long q = (n + half) >> bits;
  return ((n & ((1LL << bits) - 1)) == half) ? q & ~1LL : q;
}

int main(int argc, char** argv) {
  bool table = argc > 1 && !std::strcmp(argv[1], "table");
  int bad = 0;
  double bias = 0;
  int inside = 0;
  for (int n = -2048; n < 2048; n++) {
    in_t x;
    x.range(11, 0) = n;  // the bits of the integer, read as a number with 4 bits after the point
    int y = round_sat(x).to_int();
    if (table) std::printf("%d %d\n", n, y);
    long long want = round_even(n, 4);
    if (n >= -496 && n < 496) bias += y - n / 16.0, inside++;  // away from both ends
    want = want > 31 ? 31 : want < -32 ? -32 : want;
    bad += y != want;
  }
  if (table) return 0;
  std::printf("round_sat: %d of 4096 inputs wrong, mean error %+.3f of an output step\n", bad, bias / inside);

  // 2000 dot products of noise with a low-pass filter whose coefficients add up to 1.
  static sample_t x[TAPS];
  static coef_t h[TAPS];
  long long hi[TAPS], total = 0;
  for (int k = 0; k < TAPS; k++) total += hi[k] = std::llround(32768.0 / TAPS * (1 - std::cos(2 * M_PI * (k + 0.5) / TAPS)));
  double error = 0;
  int wrong = 0;
  unsigned seed = 3;
  for (int trial = 0; trial < 2000; trial++) {
    long long exact = 0;
    for (int k = 0; k < TAPS; k++) {
      seed = seed * 1103515245u + 12345u;
      long long v = (long long)(seed >> 16 & 0xFFFF) - 32768;
      x[k].range(15, 0) = v;
      h[k].range(15, 0) = hi[k];
      exact += v * hi[k];
    }
    double got = dot(x, h).to_double() * 32768;  // in steps of Q1.15
    error += got - exact / 32768.0;
    wrong += got != round_even(exact, 15);
  }
  std::printf("dot:       %d of 2000 results wrong, mean error %+.2f steps of 2^-15\n", wrong, error / 2000);
  return bad != 0 || wrong != 0;
}
