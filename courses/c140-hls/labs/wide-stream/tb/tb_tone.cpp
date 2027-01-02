// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What tone_source sends to the DAC: tb_tone level step count prints one 32-bit word per clock.
#include <cstdio>
#include <cstdlib>

#include "tone_source.h"

int main(int argc, char** argv) {
  if (argc != 4) return 2;
  hls::stream<ap_uint<32> > out("m_axis");
  for (long n = std::atol(argv[3]); n > 0; n--) {
    tone_source(out, std::atoi(argv[1]), std::strtoul(argv[2], nullptr, 10));
    std::printf("%08x\n", out.read().to_uint());
  }
  return 0;
}
