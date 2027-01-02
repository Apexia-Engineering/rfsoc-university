// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "leds.h"

int leds_open(XGpio *gpio, UINTPTR base) {
    int status = XGpio_Initialize(gpio, base);
    if (status != XST_SUCCESS) return status;          // gpio is not usable, and the driver will assert on it
    return gpio->IsDual ? XST_SUCCESS : XST_FAILURE;   // ours reads channel 2
}

void leds_show(XGpio *gpio, u32 pattern, u32 brightness) {
    XGpio_DiscreteWrite(gpio, 1, (brightness & 0xFF) << 8 | (pattern & 0xF));
}

u32 leds_switches(XGpio *gpio) { return XGpio_DiscreteRead(gpio, 2) & 0xF; }
u32 leds_ms(XGpio *gpio) { return XGpio_DiscreteRead(gpio, 2) >> 8; }

// The subtraction is right modulo 2^32. The counter counts modulo 2^24, so the answer has to as well.
u32 leds_elapsed(u32 from, u32 to) { return (to - from) & 0xFFFFFF; }
