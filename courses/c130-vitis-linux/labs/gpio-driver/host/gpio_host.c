// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Calls one function of leds.c, for the tests and for show.py.
//   open ADDRESS            what leds_open returns
//   show PATTERN BRIGHTNESS every bus access, and the register afterwards
//   ms START                open, and read the counter when it stands at START
//   elapsed FROM TO
//   careless ADDRESS        what happens to a program that does not look at the result of leds_open
#include <stdio.h>
#include <string.h>
#include "gpio_model.h"
#include "leds.h"

int main(int argc, char **argv) {
    XGpio gpio = {0};
    u32 a = argc > 2 ? (u32)strtoul(argv[2], NULL, 0) : 0, b = argc > 3 ? (u32)strtoul(argv[3], NULL, 0) : 0;
    if (!strcmp(argv[1], "open")) {
        printf("%d\n", leds_open(&gpio, a));
    } else if (!strcmp(argv[1], "show")) {
        if (leds_open(&gpio, 0xA0000000)) return 1;
        bus_trace = 1;
        leds_show(&gpio, a, b);
        printf("0x%05X\n", model_leds);
    } else if (!strcmp(argv[1], "ms")) {
        model_ms_at_start = a;
        if (leds_open(&gpio, 0xA0000000)) return 1;
        printf("%u %u\n", leds_ms(&gpio), leds_switches(&gpio));
    } else if (!strcmp(argv[1], "elapsed")) {
        printf("%u\n", leds_elapsed(a, b));
    } else {
        leds_open(&gpio, a);
        leds_show(&gpio, 0xF, 255);
        printf("still running\n");
    }
    return 0;
}
