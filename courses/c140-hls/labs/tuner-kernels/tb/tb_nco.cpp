// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The oscillator alone: tb_nco step count prints `cos sin` as 18-bit integers, one line per call.
#include <cstdio>
#include <cstdlib>

#include "nco.h"

int main(int argc, char** argv) {
  if (argc != 3) return 2;
  const ap_uint<32> step = std::strtoul(argv[1], nullptr, 10);
  for (long n = std::atol(argv[2]); n > 0; n--) {
    const tone_t y = nco(step);
    const ap_int<18> c = y.cos.range(), s = y.sin.range();
    std::printf("%d %d\n", int(c), int(s));
  }
  return 0;
}
