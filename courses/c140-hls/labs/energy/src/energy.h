// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// energy: the energy of a block of I/Q samples. RFSoC University, 140 module 1.
#ifndef ENERGY_H
#define ENERGY_H

#include <ap_int.h>

const int N = 1024;             // samples in a block
typedef ap_int<16> sample_t;    // I or Q, Q1.15: the integer 32768 would be full scale

// Your turn. The sum below grows with every sample. This type is too narrow for a loud
// signal: work out how many bits the largest possible sum needs, and change it.
typedef ap_uint<32> energy_t;

// The sum of I*I + Q*Q over one block, exact, in units of 2^-30 of full scale squared.
energy_t energy(const sample_t i_in[N], const sample_t q_in[N]);

#endif
