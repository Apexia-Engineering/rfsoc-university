// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The C++ version of F4's dsp48_mac. No registers, no done bit and no pipeline are written
// here: the tool adds them. What you still decide is the widths, and with them the slices.
#include "mac.h"

acc_t mac(const data_t a[N], const data_t d[N], const coef_t b[N]) {
  acc_t p = 0;
MAC:
  for (int k = 0; k < N; k++) {
#pragma HLS PIPELINE II=1
    p += (a[k] + d[k]) * b[k];  // ap_int keeps every bit: 26 + 26 gives 27, times 18 gives 45
  }
  return p;
}
