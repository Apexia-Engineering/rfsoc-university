// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// energy: the energy of a block of I/Q samples. RFSoC University, 140 module 1 (reference answer).
#ifndef ENERGY_H
#define ENERGY_H

#include <ap_int.h>

const int N = 1024;             // samples in a block
typedef ap_int<16> sample_t;    // I or Q, Q1.15: the integer 32768 would be full scale

// One square is at most 32768^2 = 2^30, I*I + Q*Q at most 2^31, and 1024 of those at most
// 2^41. That value itself has to fit, so 42 bits: the largest 41-bit number is 2^41 - 1.
typedef ap_uint<42> energy_t;

// The sum of I*I + Q*Q over one block, exact, in units of 2^-30 of full scale squared.
energy_t energy(const sample_t i_in[N], const sample_t q_in[N]);

#endif
