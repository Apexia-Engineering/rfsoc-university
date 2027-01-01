// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The averager alone, 16 bins, so that 65536 frames take a second and not an hour.
//   tb_average avg_log2 scale [scale ...]      one call for each scale
// Bin b of every frame has re = im = scale * (b + 1) / 16. Prints the words of each call.
#include <cstdio>
#include <cstdlib>

#include "average.h"

int main(int argc, char** argv) {
  const int avg_log2 = std::atoi(argv[1]);
  for (int call = 2; call < argc; call++) {
    hls::stream<cdata_t> in("in");
    hls::stream<average_t> out("out");
    for (long f = 0; f < 1L << avg_log2; f++)
      for (int n = 0; n < 16; n++) {
        const int bin = (n & 1) << 3 | (n & 2) << 1 | (n & 4) >> 1 | (n & 8) >> 3;
        cdata_t x;
        x.re = x.im = std::atof(argv[call]) * (bin + 1) / 16;
        in.write(x);
      }
    average<4>(in, out, avg_log2);
    for (int n = 0; n < 16; n++) std::printf("%llu ", (unsigned long long)out.read().to_uint64());
    std::printf("\n");
  }
  return 0;
}
