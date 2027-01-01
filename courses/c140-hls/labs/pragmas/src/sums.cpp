// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same sum with and without the pragmas of module 4. In C simulation a pragma does
// nothing, so what you can test here is the code around it.
#include "sums.h"

// The adder needs several clocks, and the next iteration needs its result: the II is the
// latency of the adder, whatever the pragma asks for.
float sum_plain(const float x[N]) {
  float sum = 0;
ADD:
  for (int n = 0; n < N; n++) {
#pragma HLS PIPELINE II=1
    sum += x[n];
  }
  return sum;
}

// Give each partial sum its own turn. One iteration takes four samples in four clocks, one for
// each partial sum, so each sum has four clocks to come back and the rate is one sample per clock.
// `part[n % LANES] += x[n]` at an II of 1 is the same idea and the same arithmetic, but then the tool
// must find out by itself that an index comes back only after four turns. Here it has nothing to prove.
// The order of the additions is another one than in sum_plain.
float sum_lanes(const float x[N]) {
  float part[LANES];
#pragma HLS ARRAY_PARTITION variable=part type=complete
CLEAR:
  for (int k = 0; k < LANES; k++) {
#pragma HLS UNROLL
    part[k] = 0;
  }
ADD:
  for (int n = 0; n < N; n += LANES) {
#pragma HLS PIPELINE II=4
  LANE:
    for (int k = 0; k < LANES; k++) {
#pragma HLS UNROLL
      part[k] += x[n + k];
    }
  }
  return (part[0] + part[1]) + (part[2] + part[3]);
}

ap_int<26> sum_int(const ap_int<16> x[N]) {
  ap_int<26> sum = 0;
ADD:
  for (int n = 0; n < N; n++) {
#pragma HLS PIPELINE II=1
    sum += x[n];
  }
  return sum;
}

// Four samples in each clock need four reads in each clock. Two memories with two ports give
// them: cyclic, because the four samples are neighbours.
ap_int<26> sum_int4(const ap_int<16> x[N]) {
#pragma HLS ARRAY_PARTITION variable=x type=cyclic factor=2
  ap_int<26> sum = 0;
ADD:
  for (int n = 0; n < N; n += LANES) {
#pragma HLS PIPELINE II=1
    ap_int<18> four = 0;
  FOUR:
    for (int k = 0; k < LANES; k++) {
#pragma HLS UNROLL
      four += x[n + k];
    }
    sum += four;
  }
  return sum;
}

// Count how often each value occurs. Each iteration reads a count and writes it back a few
// clocks later. The DEPENDENCE pragma below promises the tool that no two iterations close
// together touch the same bin. Nothing in the code makes that true.
void histogram(const ap_uint<8> x[SAMPLES], ap_uint<13> count[BINS]) {
CLEAR:
  for (int b = 0; b < BINS; b++) {
#pragma HLS PIPELINE II=1
    count[b] = 0;
  }
COUNT:
  for (int n = 0; n < SAMPLES; n++) {
#pragma HLS PIPELINE II=1
#pragma HLS DEPENDENCE variable=count type=inter false
    ap_uint<8> b = x[n];
    count[b] = count[b] + 1;
  }
}
