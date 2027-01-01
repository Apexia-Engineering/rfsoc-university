// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "fixed.h"
#include "xil_printf.h"

void print_fixed(u64 value, unsigned decimals) {
    u64 scale = 1;
    for (unsigned i = 0; i < decimals; i++) scale *= 10;
    xil_printf("%lu", value / scale);          // %lu takes 64 bits here. %d would print the lower half
    if (!decimals) return;
    xil_printf(".");
    u64 rest = value % scale;
    for (scale /= 10; scale; scale /= 10) {    // digit by digit, so that leading zeros are kept
        xil_printf("%d", (int)(rest / scale));
        rest %= scale;
    }
}
