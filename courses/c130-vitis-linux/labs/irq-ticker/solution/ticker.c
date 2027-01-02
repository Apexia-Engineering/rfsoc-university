// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "ticker.h"
#include "xinterrupt_wrap.h"

// The timer holds its interrupt line high until somebody reads its status register. The read clears it
// (UG1085), so it is done once: a second read could swallow a tick that arrived in between.
void ticker_isr(void *ticker) {
    Ticker *t = ticker;
    if (XTtcPs_GetInterruptStatus(&t->timer) & XTTCPS_IXR_INTERVAL_MASK) t->ticks++;
}

int ticker_open(Ticker *t, u32 base) {
    XTtcPs_Config *cfg = XTtcPs_LookupConfig(base);
    if (!cfg) return XST_DEVICE_NOT_FOUND;
    int status = XTtcPs_CfgInitialize(&t->timer, cfg, cfg->BaseAddress);
    if (status == XST_DEVICE_IS_STARTED) {   // a program before this one left it running
        XTtcPs_Stop(&t->timer);
        status = XTtcPs_CfgInitialize(&t->timer, cfg, cfg->BaseAddress);
    }
    if (status != XST_SUCCESS) return status;
    return XSetupInterruptSystem(t, ticker_isr, cfg->IntrId[0], cfg->IntrParent, XINTERRUPT_DEFAULT_PRIORITY);
}

int ticker_start(Ticker *t, u32 hz) {
    XInterval interval;
    u8 prescaler;
    XTtcPs_CalcIntervalFromFreq(&t->timer, hz, &interval, &prescaler);
    if (prescaler == 0xFF) return XST_INVALID_PARAM;   // the driver's way to say that it cannot be done
    XTtcPs_SetOptions(&t->timer, XTTCPS_OPTION_INTERVAL_MODE | XTTCPS_OPTION_WAVE_DISABLE);
    XTtcPs_SetInterval(&t->timer, interval);
    XTtcPs_SetPrescaler(&t->timer, prescaler);
    XTtcPs_ResetCounterValue(&t->timer);
    t->ticks = 0;
    XTtcPs_EnableInterrupts(&t->timer, XTTCPS_IXR_INTERVAL_MASK);
    XTtcPs_Start(&t->timer);
    return XST_SUCCESS;
}

void ticker_stop(Ticker *t) {
    XTtcPs_DisableInterrupts(&t->timer, XTTCPS_IXR_ALL_MASK);
    XTtcPs_Stop(&t->timer);
}
