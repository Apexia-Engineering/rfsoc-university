// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The few functions of the standalone BSP that the drivers call, for a laptop.
#include <stdio.h>
#include <stdlib.h>
#include "bus.h"
#include "sleep.h"
#include "xil_assert.h"
#include "xil_cache.h"
#include "xil_util.h"
#include "xplatform_info.h"

u32 Xil_AssertStatus;
s32 Xil_AssertWait = 1;

// AMD's version loops forever here and prints nothing, unless you gave it a callback. A test has to end.
void Xil_Assert(const char8 *File, s32 Line) {
    fflush(stdout);
    fprintf(stderr, "assert: %s line %d. On the board the program would now loop forever\n", File, (int)Line);
    exit(BUS_ASSERT);
}

u32 XGetPlatform_Info(void) { return XPLAT_ZYNQ_ULTRA_MP; }

// Time in this model only passes when somebody waits. A lab that builds AMD's xiltimer gets the real ones.
double slept_us;
__attribute__((weak)) void usleep(unsigned long us) { slept_us += us; }
__attribute__((weak)) void msleep(unsigned long ms) { slept_us += 1e3 * ms; }
__attribute__((weak)) void sleep(unsigned int s) { slept_us += 1e6 * s; }

u32 Xil_WaitForEvent(u32 RegAddr, u32 EventMask, u32 Event, u32 Timeout) {
    for (u32 i = 0; i < Timeout; i++)
        if ((Xil_In32(RegAddr) & EventMask) == Event) return XST_SUCCESS;
    return XST_FAILURE;
}

// xil_printf sends its characters here. On the board this function writes to the UART.
void outbyte(char c) { putchar(c); }
