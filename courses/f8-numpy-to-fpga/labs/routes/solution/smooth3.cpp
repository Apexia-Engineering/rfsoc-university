// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smoothing filter as C++ for high-level synthesis.
// RFSoC University, F8 module 8. Reference answer.
#include "smooth3.h"

void smooth3(const int8_t x[BLOCK], int8_t y[BLOCK]) {
#pragma HLS INTERFACE mode=axis port=x
#pragma HLS INTERFACE mode=axis port=y
  // static: these two become registers, and they survive from one call to the next.
  static int8_t d1 = 0;
  static int8_t d2 = 0;

sample:
  for (int n = 0; n < BLOCK; n++) {
#pragma HLS PIPELINE II=1
    int8_t now = x[n];              // each element of a stream is read once, in order
    int sum = now + 2 * d1 + d2;    // C widens to int; the tool trims it to 10 bits
    y[n] = (int8_t)(sum >> 2);      // rounds down, like Python's //
    d2 = d1;
    d1 = now;
  }
}
