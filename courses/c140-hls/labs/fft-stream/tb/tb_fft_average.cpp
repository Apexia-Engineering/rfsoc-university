// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for fft_average, for g++ and for Vitis HLS (C simulation and co-simulation).
//   tb_fft_average [folder]
// The folder holds samples.txt and power.txt from the capstone's golden model. The number of
// samples says how many frames to average. Returns 0 only if all 4096 words are identical.
#include <cstdio>
#include <string>

#include "fft_average.h"

int main(int argc, char** argv) {
  const std::string folder = argc > 1 ? argv[1] : ".";
  hls::stream<iq_t> samples("samples");
  hls::stream<average_t> spectrum("spectrum");

  FILE* f = std::fopen((folder + "/samples.txt").c_str(), "r");
  if (!f) { std::printf("no samples.txt in %s\n", folder.c_str()); return 2; }
  long count = 0;
  for (int i, q; std::fscanf(f, "%d %d", &i, &q) == 2; count++) {
    iq_t x;
    x.i.range() = ap_int<16>(i);
    x.q.range() = ap_int<16>(q);
    samples.write(x);
  }
  std::fclose(f);
  int avg_log2 = 0;
  while ((long(N) << avg_log2) < count) avg_log2++;
  if ((long(N) << avg_log2) != count) { std::printf("%ld samples is not 4096 x 2^k\n", count); return 2; }

  fft_average(samples, spectrum, avg_log2);

  f = std::fopen((folder + "/power.txt").c_str(), "r");
  if (!f) { std::printf("no power.txt in %s\n", folder.c_str()); return 2; }
  FILE* out = std::fopen((folder + "/kernel.txt").c_str(), "w");
  int wrong = 0;
  for (int k = 0; k < N; k++) {
    unsigned long long want = 0;
    if (std::fscanf(f, "%llu", &want) != 1) { std::printf("power.txt is short\n"); return 2; }
    const unsigned long long got = spectrum.read().to_uint64();
    if (out) std::fprintf(out, "%llu\n", got);
    if (got != want && wrong++ == 0) std::printf("first difference in bin %d: got %llu, expected %llu\n", k, got, want);
  }
  std::fclose(f);
  if (out) std::fclose(out);
  std::printf("%ld frames, %d of %d bins differ: %s\n", 1L << avg_log2, wrong, N, wrong ? "FAIL" : "PASS");
  return wrong != 0;
}
