// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for remove_mean, compiled twice.
//   Plain: one thread and streams without a limit. This is what C simulation does.
//   -DSTREAM_BOUNDED: each process in its own thread, and every stream as deep as its FIFO
//   in the hardware. If the processes block each other for good, it says which and stops.
//   An argument replaces LATE_DEPTH there, to try other depths without compiling again.
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "remove_mean.h"

int main(int argc, char** argv) {
  const int blocks = 4;
  std::vector<int> x, want, got;
  unsigned seed = 7;
  for (int b = 0; b < blocks; b++) {
    long sum = 0;
    for (int n = 0; n < BLOCK; n++) {
      seed = seed * 1103515245u + 12345u;
      x.push_back(1000 * (b + 1) + int(seed >> 16 & 0x3FF) - 512);
      sum += x.back();
    }
    int mean = int((sum + BLOCK / 2) >> 6);
    for (int n = 0; n < BLOCK; n++) want.push_back(x[b * BLOCK + n] - mean);
  }

#ifndef STREAM_BOUNDED
  (void)argc, (void)argv;
  hls::stream<sample_t> in("in");
  hls::stream<diff_t> out("out");
  for (int v : x) in.write(v);
  remove_mean(in, out, blocks);
  while (!out.empty()) got.push_back(int(out.read()));
#else
  int depth = argc > 1 ? std::atoi(argv[1]) : LATE_DEPTH;
  hls::stream<sample_t> in("in"), early("early"), late("late", depth), mean("mean");
  hls::stream<diff_t> out("out");
  std::printf("late holds %d: ", depth);
  std::fflush(stdout);
  bounded::run({
      {"source", [&] { for (int v : x) in.write(v); }},
      {"split", [&] { split(in, early, late, blocks); }},
      {"average", [&] { average(early, mean, blocks); }},
      {"subtract", [&] { subtract(late, mean, out, blocks); }},
      {"sink", [&] { for (std::size_t n = 0; n < want.size(); n++) got.push_back(int(out.read())); }},
  });
#endif

  int wrong = got.size() != want.size();
  for (std::size_t n = 0; n < got.size() && n < want.size(); n++) wrong += got[n] != want[n];
  std::printf("%zu samples out, %d wrong\n", got.size(), wrong);
  return wrong != 0;
}
