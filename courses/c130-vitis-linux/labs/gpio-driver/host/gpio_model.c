// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The gpio_blinky design as the processor sees it, and the processor's own counter. Both clocks are
// perfect here: 33.333328 MHz and 1 kHz. Two real crystals disagree by some tens of parts per million.
#include <string.h>
#include "gpio_model.h"
#include "xgpio.h"
#include "xiltimer.h"
#include "xpseudo_asm.h"

// On the board the BSP generator writes this table from the hardware description, in xgpio_g.c. The
// second entry is a single-channel GPIO of some other design.
XGpio_Config XGpio_ConfigTable[] = {
    {.Name = "xlnx,axi-gpio-2.0", .BaseAddress = 0xA0000000, .IsDual = 1, .Width = 32},
    {.Name = "xlnx,axi-gpio-2.0", .BaseAddress = 0xA0010000, .IsDual = 0, .Width = 8},
    {.Name = NULL},
};

static u64 counter, frequency;
u32 model_ms_at_start, model_switches = 0x5, model_leds;

u64 host_mfcp(const char *name) {
    if (!strcmp(name, "CNTFRQ_EL0")) return frequency;
    return counter += 16;            // CNTPCT_EL0: half a microsecond passes with every look
}
void host_mtcp(const char *name, u64 value) { if (!strcmp(name, "CNTFRQ_EL0")) frequency = value; }

static uint64_t gpio_read(BusBlock *b, uint32_t offset, int bytes) {
    (void)b; (void)bytes;
    u32 ms = (model_ms_at_start + (u32)(counter * 1000 / 33333328)) & 0xFFFFFF;
    return offset == 0 ? model_leds : offset == 8 ? ms << 8 | model_switches : 0;
}
static void gpio_write(BusBlock *b, uint32_t offset, int bytes, uint64_t v) {
    (void)b; (void)bytes;
    if (offset == 0) model_leds = (u32)v & 0x1FFFF;   // the design connects 17 of the 32 bits
}
static BusBlock gpio = {"AXI GPIO", 0xA0000000, 0x10000, gpio_read, gpio_write, NULL};

// The registers that start the system counter (AMD UG1085, IOU_SCNTRS).
static u32 reg[16];
static uint64_t get(BusBlock *b, uint32_t o, int n) { (void)b; (void)n; return reg[o / 4]; }
static void put(BusBlock *b, uint32_t o, int n, uint64_t v) { (void)b; (void)n; reg[o / 4] = (u32)v; }
static BusBlock scntrs = {"system counter", 0xFF260000, sizeof reg, get, put, NULL};

// One register of the configuration unit, with the PL's DONE bit.
static int done = 1;
static uint64_t csu_read(BusBlock *b, uint32_t o, int n) { (void)b; (void)o; (void)n; return (uint64_t)done << 3; }
static void csu_write(BusBlock *b, uint32_t o, int n, uint64_t v) { (void)b; (void)o; (void)n; (void)v; }
static BusBlock csu = {"configuration unit", 0xFFCA3010, 4, csu_read, csu_write, NULL};

static int is_set(const char *name) { const char *v = getenv(name); return v && *v; }

__attribute__((constructor)) static void attach(void) {
    bus_attach(&scntrs);
    bus_attach(&csu);
    done = !is_set("C130_NO_PL");                          // nobody has loaded the bitstream
    if (done && !is_set("C130_NO_CLOCK")) bus_attach(&gpio);   // loaded, but the block's clock stands still
}
