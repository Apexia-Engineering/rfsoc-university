// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Your work is in this file. Everything in it compiles, and on a good day with small numbers it works.
// Three of the functions are wrong in ways that this kind of code usually is. The tests say how.
#include "leds.h"

int leds_open(XGpio *gpio, UINTPTR base) {
    XGpio_Initialize(gpio, base);
    return XST_SUCCESS;
}

void leds_show(XGpio *gpio, u32 pattern, u32 brightness) {
    XGpio_DiscreteWrite(gpio, 1, brightness << 8 | pattern);
}

u32 leds_switches(XGpio *gpio) { return XGpio_DiscreteRead(gpio, 2) & 0xF; }
u32 leds_ms(XGpio *gpio) { return XGpio_DiscreteRead(gpio, 2) >> 8; }

u32 leds_elapsed(u32 from, u32 to) { return to - from; }
