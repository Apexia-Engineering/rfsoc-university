// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The module 3 design from a bare-metal program: fill IN, start, wait, check OUT.
#include "xil_io.h"
#include "xil_printf.h"

#define GPIO 0xA0000000u    // where system.tcl put them
#define BUF_IN 0xA0010000u
#define BUF_OUT 0xA0011000u
#define WORDS 1024u

int main(void) {
    for (u32 k = 0; k < WORDS; k++)
        Xil_Out32(BUF_IN + 4 * k, k << 16 | (1023u - k));  // Q = k, I = 1023 - k

    Xil_Out32(GPIO + 0x0, 0);
    Xil_Out32(GPIO + 0x0, 1);  // a run starts when bit 0 goes from 0 to 1
    u32 status = 0, tries = 0;
    do status = Xil_In32(GPIO + 0x8);
    while (!(status & 2) && ++tries < 1000000u);

    u32 wrong = 0;
    for (u32 k = 0; k < WORDS; k++)
        if (Xil_In32(BUF_OUT + 4 * k) != (((0u - k) & 0xFFFFu) << 16 | (1023u - k))) wrong++;
    xil_printf("%d of %d wrong, %d clocks\n", (int)wrong, (int)WORDS, (int)(status >> 16));
    return wrong || tries == 1000000u;
}
