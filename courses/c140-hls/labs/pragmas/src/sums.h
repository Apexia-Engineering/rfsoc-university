// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Four ways to add up 1024 numbers, and a histogram. RFSoC University, 140 module 4.
#ifndef SUMS_H
#define SUMS_H

#include <ap_int.h>

const int N = 1024;
const int LANES = 4;     // partial sums, or copies of the loop body
const int SAMPLES = 4096;
const int BINS = 256;

float sum_plain(const float x[N]);           // one adder that waits for itself
float sum_lanes(const float x[N]);           // four partial sums that take turns
ap_int<26> sum_int(const ap_int<16> x[N]);   // integers, as the loop is written
ap_int<26> sum_int4(const ap_int<16> x[N]);  // integers, four in each clock
void histogram(const ap_uint<8> x[SAMPLES], ap_uint<13> count[BINS]);

#endif
