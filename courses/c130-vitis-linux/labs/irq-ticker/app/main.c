// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The program of 130 module 5. It counts ticks at several rates, and it counts how often the main loop
// gets round in the same time. What the loop loses is what the interrupts cost.
#include "ticker.h"
#include "xil_printf.h"
#include "xiltimer.h"
#include "xparameters.h"

static Ticker ticker;

static u32 loops_in(u32 ms) {
    XTime start, now;
    u32 loops = 0;
    XTime_GetTime(&start);
    do { loops++; XTime_GetTime(&now); } while (now - start < (XTime)ms * COUNTS_PER_SECOND / 1000);
    return loops;
}

int main(void) {
    static const u32 rates[] = {1000, 10000, 100000};
    xil_printf("\n130 module 5: a timer interrupt\n");
    int status = ticker_open(&ticker, XPAR_XTTCPS_0_BASEADDR);
    if (status != XST_SUCCESS) {
        xil_printf("no timer: status %d\n", status);
        return 1;
    }
    xil_printf("the timer counts at %d Hz\n", (int)ticker.timer.Config.InputClockHz);
    u32 alone = loops_in(100);
    xil_printf("without interrupts the main loop runs %d times in 100 ms\n", (int)alone);
    for (unsigned i = 0; i < sizeof rates / sizeof rates[0]; i++) {
        ticker_start(&ticker, rates[i]);
        u32 loops = loops_in(100), ticks = ticker.ticks;
        ticker_stop(&ticker);
        u32 lost = loops < alone ? (u32)((u64)(alone - loops) * 10000 / alone) : 0;   // hundredths of a percent.
                                                 // On a real chip a slow rate can look faster than none: noise
        u32 each = ticks ? (u32)((u64)lost * 10000 / ticks) : 0;             // ns: 0.01 % of 100 ms is 10000 ns
        xil_printf("%d Hz: %d ticks in 100 ms, %d.%02d %% of the processor gone, %d ns each\n",
                   (int)rates[i], (int)ticks, (int)(lost / 100), (int)(lost % 100), (int)each);
    }
    xil_printf("done\n");
    return 0;
}
