// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Number formats for two small kernels. RFSoC University, 140 module 5.
#ifndef TYPES_H
#define TYPES_H

#include <ap_fixed.h>

// round_sat: the same job as the RTL of F4 module 1. 12 bits come in, 4 of them after the
// point. 6 bits go out, none after the point.
typedef ap_fixed<12, 8> in_t;

// Your turn, 1. This type cuts bits off and wraps. F4's hardware rounds an exact half to the
// even neighbour and clamps what does not fit. Say so in the type.
typedef ap_fixed<6, 6> out_t;

// dot: the sum of 64 products, Q1.15 times Q1.15.
const int TAPS = 64;
typedef ap_fixed<16, 1> sample_t;
typedef ap_fixed<16, 1> coef_t;

// Your turn, 2. The sum passes through this type after every single addition. Which bits does
// that cost? Give it every bit a product has after the point, and enough before it.
typedef ap_fixed<18, 3> acc_t;

// The result: Q3.15, rounded once, clamped.
typedef ap_fixed<18, 3, AP_RND_CONV, AP_SAT> result_t;

out_t round_sat(in_t x);
result_t dot(const sample_t x[TAPS], const coef_t h[TAPS]);

#endif
