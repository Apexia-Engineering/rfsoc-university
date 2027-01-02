// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Writes 50 blocks of inputs to the file named on the command line, and prints one sum for
// each block. The same file then drives the RTL.
#include <cstdio>

#include "mac.h"

static unsigned long long state = 1;
static long long noise(int bits) {
  state = state * 6364136223846793005ULL + 1442695040888963407ULL;
  return (long long)(state >> (64 - bits)) - (1LL << (bits - 1));
}

int main(int argc, char** argv) {
  std::FILE* f = argc > 1 ? std::fopen(argv[1], "w") : nullptr;
  static data_t a[N], d[N];
  static coef_t b[N];
  for (int block = 0; block < 50; block++) {
    long long want = 0;
    for (int k = 0; k < N; k++) {
      long long x = noise(26), y = noise(26), z = noise(18);
      // The largest product there is, 2^43. Sixteen of them would overflow 48 bits, so send eight.
      if (block == 0 && k < 8) x = y = -(1LL << 25), z = -(1LL << 17);
      a[k] = x, d[k] = y, b[k] = z;
      want += (x + y) * z;
      if (f) std::fprintf(f, "%lld %lld %lld\n", x, y, z);
    }
    acc_t got = mac(a, d, b);
    std::printf("%lld\n", (long long)got);
    if ((long long)got != want) return 1;
  }
  if (f) std::fclose(f);
  return 0;
}
