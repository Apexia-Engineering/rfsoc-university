// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same registers from a bare-metal program. Course 130 builds programs like this one.
#include "xil_io.h"
#include "xil_printf.h"

#define GPIO 0xA0000000u  // where build.tcl put the AXI GPIO
#define DATA 0x0u         // PG144: channel 1
#define DATA2 0x8u        // channel 2

int main(void) {
    Xil_Out32(GPIO + DATA, 1u << 16 | 255u << 8 | 0xEu);  // LEDs 1 to 3 on, LED 0 beats
    u32 status = Xil_In32(GPIO + DATA2);
    xil_printf("switches %d, buttons %d, %d ms since reset\n",
               (int)(status & 0xF), (int)(status >> 4 & 0xF), (int)(status >> 8));
    return 0;
}
