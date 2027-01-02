// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for spectrum_hls in Vitis HLS, for C simulation and co-simulation. It also compiles with g++.
//   tb_spectrum_hls [folder]
// The folder holds samples.txt and power.txt from the capstone's golden model (make vectors). The run is
// made twice, with other samples left over from the time between, and must give the same words each time.
#include <cstdio>
#include <string>
#include <vector>

#include "spectrum_hls.h"

static sample_t word(int v) {
  sample_t x;
  x.range() = ap_int<16>(v);
  return x;
}

int main(int argc, char** argv) {
  const std::string folder = argc > 1 ? argv[1] : ".";
  std::vector<sample_t> i, q;
  std::vector<unsigned long long> want;
  FILE* f = std::fopen((folder + "/samples.txt").c_str(), "r");
  if (!f) { std::printf("no samples.txt in %s\n", folder.c_str()); return 2; }
  for (int a, b; std::fscanf(f, "%d %d", &a, &b) == 2;) { i.push_back(word(a)); q.push_back(word(b)); }
  std::fclose(f);
  f = std::fopen((folder + "/power.txt").c_str(), "r");
  if (!f) { std::printf("no power.txt in %s\n", folder.c_str()); return 2; }
  for (unsigned long long p; std::fscanf(f, "%llu", &p) == 1;) want.push_back(p);
  std::fclose(f);
  int avg_log2 = 0;
  while ((long(N) << avg_log2) < long(i.size())) avg_log2++;
  if ((long(N) << avg_log2) != long(i.size()) || want.size() != size_t(N)) { std::printf("the files do not fit together\n"); return 2; }

  static average_t power[N];
  ap_uint<32> id = 0, seen = 0, frames = 0, peak_bin = 0;
  int wrong = 0;
  for (int run = 0; run < 2; run++) {
    hls::stream<sample_t> s_i("s_axis_i"), s_q("s_axis_q");
    for (int n = 0; n < STALE; n++) { s_i.write(word(run ? 20000 : -3)); s_q.write(word(n)); }
    for (size_t n = 0; n < i.size(); n++) { s_i.write(i[n]); s_q.write(q[n]); }
    spectrum_hls(s_i, s_q, avg_log2, 0, power, id, seen, frames, peak_bin);
    for (int k = 0; k < N; k++)
      if (power[k] != want[k] && wrong++ == 0)
        std::printf("run %d, bin %d: got %llu, expected %llu\n", run, k, (unsigned long long)power[k].to_uint64(), want[k]);
  }
  std::printf("id %08X, seen %u, frames %u, peak bin %u, %d words wrong: %s\n", id.to_uint(), seen.to_uint(), frames.to_uint(),
              peak_bin.to_uint(), wrong, wrong || id != ID_VALUE ? "FAIL" : "PASS");
  return wrong != 0 || id != ID_VALUE;
}
