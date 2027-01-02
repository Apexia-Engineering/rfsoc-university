// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mac: the sum of (a + d) * b over a block, the same function as dsp48_mac in F4 module 2.
// RFSoC University, 140 module 6.
#ifndef MAC_H
#define MAC_H

#include <ap_int.h>

const int N = 64;
typedef ap_int<26> data_t;   // 26 bits, so that a + d fits the 27 bits of the slice's adder
typedef ap_int<18> coef_t;
typedef ap_int<48> acc_t;

acc_t mac(const data_t a[N], const data_t d[N], const coef_t b[N]);

#endif
