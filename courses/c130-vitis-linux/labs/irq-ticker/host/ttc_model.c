// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One triple-timer counter, its interrupt line and the processor that serves it. Time moves when the
// main loop looks at the clock, and when a handler runs. From the environment:
//   C130_ISR_NS      what one interrupt costs, from the line going high to the main program going on.
//                    The default of 2000 is an assumption of this model, and not a measured number.
//   C130_TTC_HZ      the clock that really feeds the timer. Normally what the driver was told.
//   C130_TTC_RUNNING 1: an earlier program left the timer running
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ttc_model.h"
#include "xinterrupt_wrap.h"
#include "xiltimer.h"
#include "xpseudo_asm.h"
#include "xttcps.h"

// The first counter of TTC0 has interrupt 68 (UG1085), which is shared interrupt 36. The 4 in front says
// "active high level". The BSP generator writes this table from the hardware description.
XTtcPs_Config XTtcPs_ConfigTable[] = {
    {.Name = "cdns,ttc", .BaseAddress = 0xFF110000, .InputClockHz = 99999985, .IntrId = {0x4024}, .IntrParent = 0xF9010000},
    {.Name = NULL},
};

long model_handler_calls, model_expired;
static double now, next, isr_s = 2000e-9, pclk = 99999985;   // seconds, seconds and hertz
static u32 reg[0x80 / 4], pending;
static void (*handler)(void *);
static void *handler_arg;
static int inside;
static u64 frequency;

double model_seconds(void) { return now; }

static double period(void) {   // UG1085: up to the interval value and then back to 0, so one count more than the value
    u32 clk = reg[XTTCPS_CLK_CNTRL_OFFSET / 4];
    double f = clk & XTTCPS_CLK_CNTRL_PS_EN_MASK ? pclk / (2u << (clk >> XTTCPS_CLK_CNTRL_PS_VAL_SHIFT & 15)) : pclk;
    int interval_mode = reg[XTTCPS_CNT_CNTRL_OFFSET / 4] & XTTCPS_CNT_CNTRL_INT_MASK;
    return (interval_mode ? reg[XTTCPS_INTERVAL_VAL_OFFSET / 4] + 1.0 : 4294967296.0) / f;
}

static void pass(double seconds) {
    now += seconds;
    while (!(reg[XTTCPS_CNT_CNTRL_OFFSET / 4] & XTTCPS_CNT_CNTRL_DIS_MASK) && now >= next) {
        pending |= XTTCPS_IXR_INTERVAL_MASK;   // one bit. A second tick before anybody looks leaves no trace
        model_expired++;
        next += period();
    }
}

static void serve(void) {      // a level interrupt: as long as the line is high, the processor comes back
    if (inside) return;
    inside = 1;
    for (long in_a_row = 0; handler && (pending & reg[XTTCPS_IER_OFFSET / 4]); in_a_row++) {
        if (in_a_row == 500000) {
            fflush(stdout);
            fprintf(stderr, "model: %ld handler calls in a row, %.3f s, and the main program has not run\n", in_a_row, now);
            exit(MODEL_STORM);
        }
        pass(isr_s / 2);
        handler(handler_arg);
        model_handler_calls++;
        pass(isr_s / 2);
    }
    inside = 0;
}

u64 host_mfcp(const char *name) {
    if (!strcmp(name, "CNTFRQ_EL0")) return frequency;
    pass(100e-9);              // one turn of the main loop
    serve();
    return (u64)(now * 33333328);
}
void host_mtcp(const char *name, u64 value) { if (!strcmp(name, "CNTFRQ_EL0")) frequency = value; }

static uint64_t ttc_read(BusBlock *b, uint32_t o, int n) {
    (void)b; (void)n;
    if (o != XTTCPS_ISR_OFFSET) return reg[o / 4];
    u32 v = pending;
    pending = 0;               // UG1085: reading the register resets it
    return v;
}
static void ttc_write(BusBlock *b, uint32_t o, int n, uint64_t v) {
    (void)b; (void)n;
    if (o == XTTCPS_ISR_OFFSET) return;
    u32 was = reg[o / 4];
    reg[o / 4] = (u32)v;
    if (o == XTTCPS_CNT_CNTRL_OFFSET && ((v & XTTCPS_CNT_CNTRL_RST_MASK) || ((was & 1) && !(v & 1)))) {
        reg[o / 4] &= ~XTTCPS_CNT_CNTRL_RST_MASK;
        next = now + period();
    }
}
static BusBlock ttc = {"TTC0", 0xFF110000, 0x80, ttc_read, ttc_write, NULL};

static u32 scntrs_reg[16];     // the registers that start the system counter (UG1085, IOU_SCNTRS)
static uint64_t get(BusBlock *b, uint32_t o, int n) { (void)b; (void)n; return scntrs_reg[o / 4]; }
static void put(BusBlock *b, uint32_t o, int n, uint64_t v) { (void)b; (void)n; scntrs_reg[o / 4] = (u32)v; }
static BusBlock scntrs = {"system counter", 0xFF260000, sizeof scntrs_reg, get, put, NULL};

// The BSP's function programs the GIC and the processor. Here it only remembers whom to call.
int XSetupInterruptSystem(void *driver, void *function, u32 id, UINTPTR parent, u16 priority) {
    (void)priority;
    if (parent != 0xF9010000 || (id & 0xFFF) != 36) return XST_FAILURE;
    handler = (void (*)(void *))function;
    handler_arg = driver;
    return XST_SUCCESS;
}

__attribute__((constructor)) static void attach(void) {
    const char *e;
    bus_attach(&ttc);
    bus_attach(&scntrs);
    if ((e = getenv("C130_ISR_NS")) && *e) isr_s = atof(e) * 1e-9;
    if ((e = getenv("C130_TTC_HZ")) && *e) pclk = atof(e);
    reg[XTTCPS_CNT_CNTRL_OFFSET / 4] = (e = getenv("C130_TTC_RUNNING")) && *e ? 0x20 : XTTCPS_CNT_CNTRL_RESET_VALUE;
    next = now + period();
}
