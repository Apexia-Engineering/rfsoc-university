// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Test bench for channelizer, for g++ and for Vitis HLS.
//   tb_channelizer [folder]
// The folder holds in.txt (`i q`) and expected.txt (`re im`, channel 0 first), written by model.py.
// Writes kernel.txt beside them. Returns 0 only if every word is identical.
#include <cstdio>
#include <string>

#include "channelizer.h"

int main(int argc, char** argv) {
  const std::string folder = argc > 1 ? argv[1] : ".";
  FILE* in = std::fopen((folder + "/in.txt").c_str(), "r");
  FILE* want = std::fopen((folder + "/expected.txt").c_str(), "r");
  FILE* got = std::fopen((folder + "/kernel.txt").c_str(), "w");
  if (!in || !want || !got) { std::printf("in.txt and expected.txt must be in %s\n", folder.c_str()); return 2; }

  hls::stream<iq_t> samples("samples");
  hls::stream<cdata_t> channels("channels");
  long count = 0;
  for (int i, q; std::fscanf(in, "%d %d", &i, &q) == 2; count++) {
    iq_t x;
    x.i.range() = ap_int<16>(i);
    x.q.range() = ap_int<16>(q);
    samples.write(x);
  }
  int frames_log2 = 0;
  while ((long(M) << frames_log2) < count) frames_log2++;
  if ((long(M) << frames_log2) != count) { std::printf("%ld samples is not 16 x 2^k\n", count); return 2; }

  channelizer(samples, channels, frames_log2);

  long wrong = 0;
  for (long n = 0; n < count; n++) {
    const cdata_t y = channels.read();
    const ap_int<24> re = y.re.range(), im = y.im.range();
    std::fprintf(got, "%d %d\n", int(re), int(im));
    int wr, wi;
    if (std::fscanf(want, "%d %d", &wr, &wi) != 2) { std::printf("expected.txt is short\n"); return 2; }
    if ((wr != int(re) || wi != int(im)) && wrong++ == 0)
      std::printf("first difference in frame %ld, channel %ld: got %d %d, expected %d %d\n", n / M, n % M, int(re), int(im), wr, wi);
  }
  std::fclose(got);
  std::printf("%ld of %ld words differ: %s\n", wrong, count, wrong ? "FAIL" : "PASS");
  return wrong != 0;
}
