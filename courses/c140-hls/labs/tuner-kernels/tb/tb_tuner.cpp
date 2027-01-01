// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for tuner, for g++ and for Vitis HLS.
//   tb_tuner [folder]
// The folder holds in.txt (first line the step, then `i q`) and expected.txt (`i q`), written by
// tuner_model.py. Writes kernel.txt beside them. Returns 0 only if every sample is identical.
#include <cstdio>
#include <string>

#include "tuner.h"

int main(int argc, char** argv) {
  const std::string folder = argc > 1 ? argv[1] : ".";
  FILE* in = std::fopen((folder + "/in.txt").c_str(), "r");
  FILE* want = std::fopen((folder + "/expected.txt").c_str(), "r");
  FILE* got = std::fopen((folder + "/kernel.txt").c_str(), "w");
  if (!in || !want || !got) { std::printf("in.txt and expected.txt must be in %s\n", folder.c_str()); return 2; }
  unsigned long step;
  if (std::fscanf(in, "%lu", &step) != 1) return 2;

  hls::stream<iq_t> samples("samples");
  hls::stream<base_iq_t> baseband("baseband");
  long count = 0, wrong = 0;
  for (int i, q; std::fscanf(in, "%d %d", &i, &q) == 2; count++) {
    iq_t x;
    x.i.range() = ap_int<16>(i);
    x.q.range() = ap_int<16>(q);
    samples.write(x);
    tuner(samples, baseband, step);                       // one call is one clock
    const base_iq_t y = baseband.read();
    const ap_int<18> yi = y.i.range(), yq = y.q.range();
    std::fprintf(got, "%d %d\n", int(yi), int(yq));
    int wi = 0, wq = 0;
    if (std::fscanf(want, "%d %d", &wi, &wq) != 2) { std::printf("expected.txt is short\n"); return 2; }
    if ((wi != int(yi) || wq != int(yq)) && wrong++ == 0)
      std::printf("first difference at sample %ld: got %d %d, expected %d %d\n", count, int(yi), int(yq), wi, wq);
  }
  std::fclose(got);
  std::printf("%ld of %ld samples differ: %s\n", wrong, count, wrong || !count ? "FAIL" : "PASS");
  return wrong != 0 || count == 0;
}
