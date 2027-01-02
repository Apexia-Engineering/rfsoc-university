// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Runs the board's hello.c as it is, with the processor's registers and its counter from a model.
#include <string.h>
#include "bus.h"
#include "xiltimer.h"
#include "xpseudo_asm.h"

static u64 counter, frequency;
u64 host_mfcp(const char *name) {
    if (!strcmp(name, "currentEL")) return 3 << 2;    // the standalone BSP's default
    if (!strcmp(name, "CNTFRQ_EL0")) return frequency;
    return ++counter;                                 // CNTPCT_EL0: time passes while you look at it
}
void host_mtcp(const char *name, u64 value) { if (!strcmp(name, "CNTFRQ_EL0")) frequency = value; }

// The registers that start the system counter (AMD UG1085, IOU_SCNTRS).
static u32 reg[16];
static uint64_t get(BusBlock *b, uint32_t o, int n) { (void)b; (void)n; return reg[o / 4]; }
static void put(BusBlock *b, uint32_t o, int n, uint64_t v) { (void)b; (void)n; reg[o / 4] = (u32)v; }
static BusBlock scntrs = {"system counter", 0xFF260000, sizeof reg, get, put, NULL};
__attribute__((constructor)) static void attach(void) { bus_attach(&scntrs); }
