// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smoothing filter as C++ for high-level synthesis.
// RFSoC University, F8 module 8.
//
// Your turn. This is the C that a careful programmer writes first, and the same
// two bugs as module 4 are in it, in their C form. Run `make test` and read the
// numbers before you read the code.
#include "smooth3.h"

void smooth3(const int8_t x[BLOCK], int8_t y[BLOCK]) {
#pragma HLS INTERFACE mode=axis port=x
#pragma HLS INTERFACE mode=axis port=y
  int8_t d1 = 0;
  int8_t d2 = 0;

sample:
  for (int n = 0; n < BLOCK; n++) {
#pragma HLS PIPELINE II=1
    int8_t now = x[n];              // each element of a stream is read once, in order
    int sum = now + 2 * d1 + d2;
    y[n] = (int8_t)(sum / 4);
    d2 = d1;
    d1 = now;
  }
}
