// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The small layer that the rest of a program talks to, instead of to the AXI GPIO's bits.
//
// The design is course 120's gpio_blinky. Channel 1 goes out: bits 3:0 the LEDs, 15:8 their brightness,
// 16 lets LED 0 beat. Channel 2 comes in: bits 3:0 the switches, 7:4 the buttons, 31:8 the milliseconds
// since the PL came out of reset, counted by the PL's own clock.
#ifndef LEDS_H
#define LEDS_H
#include "xgpio.h"

// XST_SUCCESS, or what went wrong: XST_DEVICE_NOT_FOUND when the hardware description has no GPIO at
// this address, XST_FAILURE when it has one that cannot be ours because it has a single channel.
int leds_open(XGpio *gpio, UINTPTR base);

// Show a pattern on the four LEDs. Values that do not fit are cut to size: they must not spill into
// the field next door.
void leds_show(XGpio *gpio, u32 pattern, u32 brightness);

u32 leds_switches(XGpio *gpio);
u32 leds_ms(XGpio *gpio);                 // milliseconds since reset, 24 bits

// Milliseconds from one reading to a later one. The counter starts again at 0 after 2^24 of them.
u32 leds_elapsed(u32 from, u32 to);
#endif
