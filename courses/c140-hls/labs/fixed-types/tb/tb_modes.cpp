// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What ap_int and ap_fixed do, printed. Nothing here is a claim: run it and read.
#include <ap_fixed.h>
#include <ap_int.h>

#include <cmath>
#include <cstdio>

// Push every 12-bit number with 4 bits after the point through a mode, and average the error.
template <ap_q_mode Q>
static void rounding(const char* name) {
  double sum = 0;
  for (int n = -2048; n < 2048; n++) {
    ap_fixed<12, 8> x;
    x.range(11, 0) = n;
    ap_fixed<9, 9, Q> y = x;
    sum += y.to_double() - x.to_double();
  }
  ap_fixed<3, 2, Q> up = 1.25, down = -1.25;
  ap_fixed<9, 9, Q> a = 0.5, b = 1.5, c = -0.5;
  std::printf("%-15s %+5.1f %+5.1f   %+3.0f %+3.0f %+3.0f    %+.4f\n", name, up.to_double(), down.to_double(), a.to_double(),
              b.to_double(), c.to_double(), sum / 4096);
}

template <ap_o_mode O>
static void overflow(const char* name) {
  ap_fixed<4, 4, AP_TRN, O> high = 19, low = -19, just = 8;
  std::printf("%-15s %+4.0f %+4.0f %+4.0f\n", name, high.to_double(), low.to_double(), just.to_double());
}

int main() {
  std::printf("rounding mode   +1.25 -1.25   0.5 1.5 -0.5   mean error (steps)\n");
  rounding<AP_TRN>("AP_TRN");
  rounding<AP_TRN_ZERO>("AP_TRN_ZERO");
  rounding<AP_RND>("AP_RND");
  rounding<AP_RND_ZERO>("AP_RND_ZERO");
  rounding<AP_RND_MIN_INF>("AP_RND_MIN_INF");
  rounding<AP_RND_INF>("AP_RND_INF");
  rounding<AP_RND_CONV>("AP_RND_CONV");

  std::printf("\noverflow mode    +19  -19   +8   into 4 bits, -8 to 7\n");
  overflow<AP_WRAP>("AP_WRAP");
  overflow<AP_SAT>("AP_SAT");
  overflow<AP_SAT_SYM>("AP_SAT_SYM");
  overflow<AP_SAT_ZERO>("AP_SAT_ZERO");

  std::printf("\nwhat the expression gives                          bits  before the point  value\n");
  ap_fixed<16, 1> x = 0.5, y = 0.75;
  auto product = x * y;
  auto sum = x + y;
  std::printf("ap_fixed<16,1> times ap_fixed<16,1>                %4d  %16d  %g\n", product.width, product.iwidth, product.to_double());
  std::printf("ap_fixed<16,1> plus ap_fixed<16,1>                 %4d  %16d  %g\n", sum.width, sum.iwidth, sum.to_double());
  ap_fixed<16, 1> kept = x + y;
  std::printf("the same sum, stored in ap_fixed<16,1>             %4d  %16d  %g\n", kept.width, kept.iwidth, kept.to_double());
  ap_fixed<16, 1> one = 1.0;
  ap_fixed<16, 1, AP_TRN, AP_SAT> clamped = 1.0;
  std::printf("1.0 stored in ap_fixed<16,1>                       %4d  %16d  %g\n", one.width, one.iwidth, one.to_double());
  std::printf("1.0 stored in ap_fixed<16,1,AP_TRN,AP_SAT>         %4d  %16d  %.6f\n", clamped.width, clamped.iwidth, clamped.to_double());
  ap_int<8> byte = 100;
  auto shifted = byte << 1;
  ap_int<9> wide = byte;
  std::printf("ap_int<8>(100) << 1                                %4d  %16d  %d\n", shifted.width, shifted.width, int(shifted));
  std::printf("ap_int<9>(ap_int<8>(100)) << 1                     %4d  %16d  %d\n", (wide << 1).width, (wide << 1).width, int(wide << 1));

  std::printf("\na cosine of amplitude 1.0, 64 samples per cycle, in ap_fixed<16,1>\nsample ");
  for (int n = 62; n <= 66; n++) std::printf("%10d", n);
  std::printf("\nvalue  ");
  for (int n = 62; n <= 66; n++) std::printf("%10.6f", ap_fixed<16, 1>(std::cos(2 * M_PI * n / 64)).to_double());
  std::printf("\n");
  return 0;
}
