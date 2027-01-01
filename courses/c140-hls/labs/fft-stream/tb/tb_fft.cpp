// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The FFT alone: tb_fft avg_log2 < in.txt > out.txt. Lines of `re im`, as 24-bit integers.
// Bins come out the way the hardware sends them: bit-reversed.
#include <cstdio>
#include <cstdlib>

#include "fft_stream.h"

int main(int argc, char** argv) {
  const int avg_log2 = argc > 1 ? std::atoi(argv[1]) : 0;
  const long count = 4096L << avg_log2;
  hls::stream<cdata_t> in("in"), out("out");
  for (long n = 0; n < count; n++) {
    int re, im;
    if (std::scanf("%d %d", &re, &im) != 2) return 2;
    cdata_t x;
    x.re.range() = ap_int<24>(re);
    x.im.range() = ap_int<24>(im);
    in.write(x);
  }
  fft4096(in, out, avg_log2);
  for (long n = 0; n < count; n++) {
    const cdata_t y = out.read();
    const ap_int<24> re = y.re.range(), im = y.im.range();
    std::printf("%d %d\n", int(re), int(im));
  }
  return 0;
}
