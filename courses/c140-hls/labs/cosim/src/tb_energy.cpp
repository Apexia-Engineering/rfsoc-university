// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A test bench that always passes. RFSoC University, 140 module 7.
//
// It compiles, it calls the kernel, it prints a comforting line, and co-simulation reports a
// pass whatever the RTL does. Your turn: make it fail for each of the three broken versions of
// the RTL (python3 cosim.py --all), and still pass for the good one.
#include <cmath>
#include <cstdio>

#include "energy.h"

int main() {
  static sample_t i_in[N], q_in[N];
  for (int n = 0; n < N; n++) {
    i_in[n] = int(std::lround(8000 * std::cos(0.1 * n)));
    q_in[n] = int(std::lround(8000 * std::sin(0.1 * n)));
  }
  energy_t e = energy(i_in, q_in);
  std::printf("energy = %lld\n", (long long)e);
  std::printf("Test passed\n");
  return 0;
}
