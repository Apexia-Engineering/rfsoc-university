// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A test bench that can say no. RFSoC University, 140 module 7 (reference answer).
//   - It works out every answer itself, in another way than the kernel does.
//   - It calls the kernel several times. One call cannot show what is left over from the last
//     one, and it gives co-simulation no interval to measure.
//   - It sends the extremes. A tone at full scale needs 40 bits; only I and Q at -32768
//     together need the 42nd.
//   - main() returns something other than 0 when anything is wrong.
#include <cstdio>

#include "energy.h"

static sample_t i_in[N], q_in[N];

static int check(const char* name) {
  long long want = 0;
  for (int n = 0; n < N; n++) want += (long long)int(i_in[n]) * int(i_in[n]) + (long long)int(q_in[n]) * int(q_in[n]);
  long long got = (long long)energy(i_in, q_in);
  if (got != want) std::printf("%s: expected %lld, got %lld\n", name, want, got);
  return got != want;
}

int main() {
  int failures = 0;
  for (int n = 0; n < N; n++) i_in[n] = q_in[n] = -32768;
  failures += check("largest block");
  for (int n = 0; n < N; n++) i_in[n] = q_in[n] = 0;
  failures += check("silence after a loud block");
  i_in[N - 1] = 100;
  failures += check("only the last sample");
  i_in[N - 1] = 0;
  i_in[0] = -100;
  failures += check("only the first sample");
  unsigned seed = 1;  // a fixed seed: both passes of co-simulation must see the same data
  for (int n = 0; n < N; n++) {
    seed = seed * 1103515245u + 12345u;
    i_in[n] = int(seed >> 16 & 0xFFFF) - 32768;
    seed = seed * 1103515245u + 12345u;
    q_in[n] = int(seed >> 16 & 0xFFFF) - 32768;
  }
  failures += check("noise");
  std::printf("%d of 5 blocks wrong\n", failures);
  return failures != 0;
}
