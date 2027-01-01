// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Calls ticker.c, for the tests and for show.py.
//   open ADDRESS    what ticker_open returns
//   start HZ        what ticker_start returns
//   run HZ MS       ticks counted, times the timer expired, handler calls, and turns of the main loop
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ticker.h"
#include "ttc_model.h"
#include "xiltimer.h"

int main(int argc, char **argv) {
    static Ticker t;
    u32 a = argc > 2 ? (u32)strtoul(argv[2], NULL, 0) : 0, ms = argc > 3 ? (u32)strtoul(argv[3], NULL, 0) : 0;
    if (!strcmp(argv[1], "open")) {
        printf("%d\n", ticker_open(&t, a));
        return 0;
    }
    int status = ticker_open(&t, 0xFF110000);
    if (status) { printf("open: %d\n", status); return 1; }
    status = ticker_start(&t, a);
    if (!strcmp(argv[1], "start")) { printf("%d\n", status); return 0; }
    if (status) { printf("start: %d\n", status); return 1; }
    double end = model_seconds() + ms * 1e-3;
    long turns = 0;
    for (XTime now; model_seconds() < end; turns++) XTime_GetTime(&now);
    u32 ticks = t.ticks;
    long expired = model_expired, calls = model_handler_calls;
    ticker_stop(&t);
    printf("%u %ld %ld %ld\n", ticks, expired, calls, turns);
    return 0;
}
