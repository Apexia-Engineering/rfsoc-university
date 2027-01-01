// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The test bench the kernels came with. It passes. What does it not ask?
#include <cstdio>

#include "kernels.h"

int main() {
  int bad = 0;

  const bool a = half(0.5) == sample_t(0.25) && half(-0.5) == sample_t(-0.25);
  std::printf("half          0.5 gives 0.25, -0.5 gives -0.25        %s\n", a ? "ok" : "WRONG");
  bad += !a;

  sample_t block[16];
  for (int n = 0; n < 16; n++) block[n] = 0.25;
  const bool b = block_mean(block) == sample_t(0.25);
  std::printf("block_mean    a constant 0.25 gives 0.25              %s\n", b ? "ok" : "WRONG");
  bad += !b;

  const bool c = magnitude(3000, -4000) == 25000000u;
  std::printf("magnitude     3000, -4000 gives 25000000              %s\n", c ? "ok" : "WRONG");
  bad += !c;

  ap_int<16> ramp[65] = {0};                              // one more than needed, "to be safe"
  for (int n = 0; n < 64; n++) ramp[n] = n < 32 ? 0 : 1000;
  ramp[64] = ramp[63];
  const bool d = largest_step(ramp) == 1000;
  std::printf("largest_step  one step of 1000 gives 1000             %s\n", d ? "ok" : "WRONG");
  bad += !d;
  return bad;
}
