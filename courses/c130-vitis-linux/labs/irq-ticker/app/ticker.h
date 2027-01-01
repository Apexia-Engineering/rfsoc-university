// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A periodic interrupt from one of the processor's triple-timer counters (TTC).
#ifndef TICKER_H
#define TICKER_H
#include "xttcps.h"

typedef struct {
    XTtcPs timer;
    volatile u32 ticks;   // the handler writes it and the program reads it: volatile, or the program may never look again
} Ticker;

// Find the timer, stop it if an earlier program left it running, and connect its interrupt.
// XST_SUCCESS, or XST_DEVICE_NOT_FOUND when the hardware description has no timer at this address.
int ticker_open(Ticker *t, u32 base);

// Start ticking. XST_INVALID_PARAM when the timer cannot make this rate from its clock.
int ticker_start(Ticker *t, u32 hz);
void ticker_stop(Ticker *t);

void ticker_isr(void *ticker);   // the interrupt handler
#endif
