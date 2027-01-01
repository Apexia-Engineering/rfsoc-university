// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for energy. It works out every answer a second way, in 64-bit integers, and
// main() returns 0 only if all of them agree. That return value is the only thing Vitis HLS
// looks at, in C simulation and in co-simulation.
#include <cmath>
#include <cstdio>

#include "energy.h"

static sample_t i_in[N], q_in[N];

// One block: fill the inputs, call the function, compare.
static int block(const char* name, double amplitude, bool worst = false) {
  long long want = 0;
  for (int n = 0; n < N; n++) {
    double phase = 2 * M_PI * 37 * n / N;
    int i = worst ? -32768 : int(std::lround(32767 * amplitude * std::cos(phase)));
    int q = worst ? -32768 : int(std::lround(32767 * amplitude * std::sin(phase)));
    i_in[n] = i;
    q_in[n] = q;
    want += (long long)i * i + (long long)q * q;
  }
  long long got = (long long)energy(i_in, q_in);
  std::printf("%-22s expected %14lld   got %14lld   %s\n", name, want, got, got == want ? "ok" : "WRONG");
  return got != want;
}

int main() {
  int failures = 0;
  failures += block("silence", 0.0);
  failures += block("tone at -40 dBFS", 0.01);
  failures += block("tone at -26 dBFS", 0.05);
  failures += block("tone at -20 dBFS", 0.1);
  failures += block("tone at  -6 dBFS", 0.5);
  failures += block("tone at   0 dBFS", 1.0);
  failures += block("every sample -32768", 0, true);
  std::printf("%d of 7 blocks wrong\n", failures);
  return failures != 0;
}
