// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Your work is in this file. It compiles, and it is how a first attempt often looks. Three things are
// missing. One of them stops the whole processor.
#include "ticker.h"
#include "xinterrupt_wrap.h"

void ticker_isr(void *ticker) {
    Ticker *t = ticker;
    t->ticks++;
}

int ticker_open(Ticker *t, u32 base) {
    XTtcPs_Config *cfg = XTtcPs_LookupConfig(base);
    if (!cfg) return XST_DEVICE_NOT_FOUND;
    int status = XTtcPs_CfgInitialize(&t->timer, cfg, cfg->BaseAddress);
    if (status != XST_SUCCESS) return status;
    return XSetupInterruptSystem(t, ticker_isr, cfg->IntrId[0], cfg->IntrParent, XINTERRUPT_DEFAULT_PRIORITY);
}

int ticker_start(Ticker *t, u32 hz) {
    XInterval interval;
    u8 prescaler;
    XTtcPs_CalcIntervalFromFreq(&t->timer, hz, &interval, &prescaler);
    XTtcPs_SetOptions(&t->timer, XTTCPS_OPTION_INTERVAL_MODE | XTTCPS_OPTION_WAVE_DISABLE);
    XTtcPs_SetInterval(&t->timer, interval);
    XTtcPs_SetPrescaler(&t->timer, prescaler);
    t->ticks = 0;
    XTtcPs_EnableInterrupts(&t->timer, XTTCPS_IXR_INTERVAL_MASK);
    XTtcPs_Start(&t->timer);
    return XST_SUCCESS;
}

void ticker_stop(Ticker *t) {
    XTtcPs_DisableInterrupts(&t->timer, XTTCPS_IXR_ALL_MASK);
    XTtcPs_Stop(&t->timer);
}
