// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for wide_tuner, for g++ and for Vitis HLS.
//   tb_wide [folder]
// The folder holds in.txt (first line the step, then one 128-bit word of I and one of Q per line, in
// hex) and expected.txt (`i q`), written by model.py. Writes kernel.txt beside them. Returns 0 only if
// every sample is identical.
#include <cstdio>
#include <string>

#include "wide.h"

static word_t word(const char* hex) {
  word_t w = 0;
  for (int lane = 0; lane < LANES; lane++) {
    unsigned v = 0;
    std::sscanf(hex + 4 * (LANES - 1 - lane), "%4x", &v);
    w.range(16 * lane + 15, 16 * lane) = v;
  }
  return w;
}

int main(int argc, char** argv) {
  const std::string folder = argc > 1 ? argv[1] : ".";
  FILE* in = std::fopen((folder + "/in.txt").c_str(), "r");
  FILE* want = std::fopen((folder + "/expected.txt").c_str(), "r");
  FILE* got = std::fopen((folder + "/kernel.txt").c_str(), "w");
  if (!in || !want || !got) { std::printf("in.txt and expected.txt must be in %s\n", folder.c_str()); return 2; }
  unsigned long step;
  if (std::fscanf(in, "%lu", &step) != 1) return 2;

  hls::stream<word_t> s_i("s_axis_i"), s_q("s_axis_q");
  hls::stream<base_iq_t> out("out");
  long count = 0, wrong = 0;
  for (char a[33], b[33]; std::fscanf(in, "%32s %32s", a, b) == 2; count++) {
    s_i.write(word(a));
    s_q.write(word(b));
    wide_tuner(s_i, s_q, out, step);
    const base_iq_t y = out.read();
    const ap_int<18> yi = y.i.range(), yq = y.q.range();
    std::fprintf(got, "%d %d\n", int(yi), int(yq));
    int wi, wq;
    if (std::fscanf(want, "%d %d", &wi, &wq) != 2) { std::printf("expected.txt is short\n"); return 2; }
    if ((wi != int(yi) || wq != int(yq)) && wrong++ == 0)
      std::printf("first difference at output %ld: got %d %d, expected %d %d\n", count, int(yi), int(yq), wi, wq);
  }
  std::fclose(got);
  std::printf("%ld of %ld outputs differ: %s\n", wrong, count, wrong || !count ? "FAIL" : "PASS");
  return wrong != 0 || count == 0;
}
