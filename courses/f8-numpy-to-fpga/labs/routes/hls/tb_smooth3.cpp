// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The eight samples of module 4, sent as two calls of four. The same file is the
// test bench for C simulation and for C/RTL co-simulation in Vitis HLS: main
// returns 0 only if every output is right.
#include <cstdio>

#include "smooth3.h"

int main() {
  const int8_t x[8] = {127, 127, 127, -128, -128, -128, 0, 0};
  const int8_t want[8] = {31, 95, 127, 63, -65, -128, -96, -32};
  int8_t got[8];
  smooth3(x, got);
  smooth3(x + 4, got + 4);
  int wrong = 0;
  printf("   n      x   want    got\n");
  for (int n = 0; n < 8; n++) {
    bool ok = got[n] == want[n];
    wrong += !ok;
    printf("%4d %6d %6d %6d%s\n", n, x[n], want[n], got[n], ok ? "" : "   <--");
  }
  printf("%d of 8 outputs wrong\n", wrong);
  return wrong ? 1 : 0;
}
