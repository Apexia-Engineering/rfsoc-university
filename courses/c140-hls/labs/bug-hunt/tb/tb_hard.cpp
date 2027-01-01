// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Better questions for the same kernels. tb_hard name prints numbers; tests/test_bug_hunt.py judges them.
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "kernels.h"

static int raw(sample_t x) { return int(ap_int<16>(x.range())); }

int main(int argc, char** argv) {
  if (argc != 2) return 2;
  if (!std::strcmp(argv[1], "half")) {                    // the mean error over every possible input, in LSB
    double sum = 0;
    for (int v = -32768; v < 32768; v++) {
      sample_t x;
      x.range() = ap_int<16>(v);
      sum += raw(half(x)) - v / 2.0;
    }
    std::printf("%.4f\n", sum / 65536);
  } else if (!std::strcmp(argv[1], "block_mean")) {       // three blocks: 0.25, 0.25, 0
    for (int b = 0; b < 3; b++) {
      sample_t x[16];
      for (int n = 0; n < 16; n++) x[n] = b < 2 ? 0.25 : 0.0;
      std::printf("%d\n", raw(block_mean(x)));
    }
  } else if (!std::strcmp(argv[1], "magnitude")) {        // the corner of the input range
    std::printf("%llu\n", (unsigned long long)magnitude(-32768, -32768).to_uint64());
  } else {                                                // a block that is exactly 64 long
    ap_int<16>* x = new ap_int<16>[64];
    for (int n = 0; n < 64; n++) x[n] = 20000;
    std::printf("%u\n", largest_step(x).to_uint());
    delete[] x;
  }
  return 0;
}
