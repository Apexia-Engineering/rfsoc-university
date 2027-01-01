// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Feeds in.txt (I and Q per line) to the generated 4096-point FFT, one sample per clock, and
// writes every valid output. Prints the clock count and the time.
#include "VSpectrumAnalyser_src_FFT_HDL_Optimized_4096.h"
#include "verilated.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
  const long want = argc > 1 ? std::atol(argv[1]) : 4096;
  auto *dut = new VSpectrumAnalyser_src_FFT_HDL_Optimized_4096;
  std::FILE *in = std::fopen("in.txt", "r"), *out = std::fopen("out.txt", "w");
  if (!in || !out) return 1;
  auto tick = [&] { dut->clk = 0; dut->eval(); dut->clk = 1; dut->eval(); };
  auto sign28 = [](unsigned v) { return static_cast<int>(v << 4) >> 4; };
  dut->enb_1_16_0 = 1;                    // the design ties this to clk_enable: see inventory.py
  dut->reset = 1;
  for (int i = 0; i < 10; i++) tick();
  dut->reset = 0;
  long clocks = 0, got = 0, first = -1;
  const auto t0 = std::chrono::steady_clock::now();
  while (got < want && clocks < 100000000) {
    int i, q;
    dut->validIn = std::fscanf(in, "%d %d", &i, &q) == 2;
    if (dut->validIn) { dut->dataIn_re = i & 0xFFFF; dut->dataIn_im = q & 0xFFFF; }
    tick();
    clocks++;
    if (dut->validOut) {
      if (first < 0) first = clocks;
      std::fprintf(out, "%d %d\n", sign28(dut->dataOut_re), sign28(dut->dataOut_im));
      got++;
    }
  }
  const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
  std::printf("%ld %ld %.6f\n", clocks, first, s);
  return got == want ? 0 : 1;
}
