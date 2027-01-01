// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A streaming radix-2 FFT for Vitis HLS: one sample in and one bin out per clock.
// The same arithmetic, bit for bit, as the capstone's golden model
// (capstone/model/spectrum_model.py): 24-bit data, 18-bit twiddles, halved at every
// stage and rounded once per stage, half to even. Bins come out in bit-reversed order.
//
// Each stage is one process with one loop, and the loop runs for the whole call:
// n * 2^avg_log2 samples, then D more turns to empty its delay line.
#ifndef C140_FFT_STREAM_H
#define C140_FFT_STREAM_H

#include <ap_fixed.h>
#include <ap_int.h>
#include <hls_stream.h>

#include <cmath>

#ifndef TWIDDLE_BITS
#define TWIDDLE_BITS 18                                   // make compare TWIDDLES=12 tries fewer
#endif

typedef ap_fixed<24, 2, AP_RND_CONV, AP_WRAP> data_t;     // FFT data, Q2.22
typedef ap_fixed<TWIDDLE_BITS, 2, AP_RND, AP_WRAP> twiddle_t;  // Q2.16, so 1.0 fits exactly
typedef ap_fixed<25, 3> wide_t;                           // a sum or difference of two data_t
typedef ap_fixed<26 + TWIDDLE_BITS, 6> product_t;         // the sum of two wide_t * twiddle_t, exact
typedef ap_uint<5> log2_t;                                // 0 to 16
typedef ap_uint<30> count_t;                              // up to 4096 * 65536 samples, and a few

struct cdata_t { data_t re, im; };
struct cwide_t { wide_t re, im; };

// Divide by two without losing the last bit: keep the bits, move the binary point.
// (x >> 1 would drop it, because the result of a shift has the type of x.)
// The one rounding of the stage happens when the result becomes a data_t.
template <int W, int I>
data_t halve(ap_fixed<W, I> x) {
#pragma HLS inline
  ap_fixed<W, I - 1> y;
  y.range() = x.range();
  return y;
}

// exp(-j 2 pi k / L). Constant, so Vitis HLS turns it into a ROM.
template <int L>
void init_twiddles(twiddle_t re[L / 2], twiddle_t im[L / 2]) {
  for (int k = 0; k < L / 2; k++) {
    const double angle = 2.0 * 3.14159265358979323846 * k / L;
    re[k] = std::cos(angle);
    im[k] = -std::sin(angle);
  }
}

// One stage for blocks of L samples. While the second half of a block arrives, each sample
// meets its partner from the first half: the sum goes out, the difference goes into the
// delay line. While the next first half arrives, the differences come out, turned.
template <int N, int L>
void fft_stage(hls::stream<cdata_t>& in, hls::stream<cdata_t>& out, log2_t avg_log2) {
  const int D = L / 2;
  const count_t count = count_t(N) << avg_log2;

  twiddle_t w_re[D], w_im[D];
  init_twiddles<L>(w_re, w_im);

  static cwide_t delay[D];
#pragma HLS if (D <= 8) array_partition variable=delay type=complete

STAGE:
  for (count_t i = 0; i < count + D; i++) {
#pragma HLS pipeline II=1
#pragma HLS loop_tripcount min=N + D max=N + D
    // The same word comes round again after D turns, never sooner.
#pragma HLS dependence variable=delay type=inter distance=D true
    const int k = i & (D - 1);
    const bool second_half = (i & D) != 0;

    cdata_t x = {0, 0};
    if (i < count) x = in.read();

    const cwide_t old = delay[k];
    cwide_t keep;
    cdata_t y;
    if (second_half) {
      y.re = halve<25, 3>(old.re + x.re);
      y.im = halve<25, 3>(old.im + x.im);
      keep.re = old.re - x.re;
      keep.im = old.im - x.im;
    } else {
      if (L <= 4) {                                       // W is 1 or -j: no multiplier
        y.re = halve<25, 3>(k == 0 ? old.re : old.im);
        y.im = halve<25, 3>(k == 0 ? old.im : wide_t(-old.re));
      } else {
        const product_t p_re = old.re * w_re[k] - old.im * w_im[k];
        const product_t p_im = old.re * w_im[k] + old.im * w_re[k];
        y.re = halve(p_re);
        y.im = halve(p_im);
      }
      keep.re = x.re;
      keep.im = x.im;
    }
    delay[k] = keep;
    if (i >= D) out.write(y);
  }
}

inline void fft4096(hls::stream<cdata_t>& in, hls::stream<cdata_t>& out, log2_t avg_log2) {
#pragma HLS dataflow
  hls::stream<cdata_t> s1("s1"), s2("s2"), s3("s3"), s4("s4"), s5("s5"), s6("s6");
  hls::stream<cdata_t> s7("s7"), s8("s8"), s9("s9"), s10("s10"), s11("s11");
  fft_stage<4096, 4096>(in, s1, avg_log2);
  fft_stage<4096, 2048>(s1, s2, avg_log2);
  fft_stage<4096, 1024>(s2, s3, avg_log2);
  fft_stage<4096, 512>(s3, s4, avg_log2);
  fft_stage<4096, 256>(s4, s5, avg_log2);
  fft_stage<4096, 128>(s5, s6, avg_log2);
  fft_stage<4096, 64>(s6, s7, avg_log2);
  fft_stage<4096, 32>(s7, s8, avg_log2);
  fft_stage<4096, 16>(s8, s9, avg_log2);
  fft_stage<4096, 8>(s9, s10, avg_log2);
  fft_stage<4096, 4>(s10, s11, avg_log2);
  fft_stage<4096, 2>(s11, out, avg_log2);
}

#endif
