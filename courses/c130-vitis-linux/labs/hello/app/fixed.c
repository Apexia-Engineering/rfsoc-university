// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "fixed.h"
#include "xil_printf.h"

// Your work: this is the first thing everybody writes. It is right for 33.333328 and wrong for 33.000005.
void print_fixed(u64 value, unsigned decimals) {
    unsigned scale = 1;
    while (decimals--) scale *= 10;
    xil_printf("%d.%d", (int)(value / scale), (int)(value % scale));
}
