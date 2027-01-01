// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The program of 130 module 3. It uses the PL's millisecond counter to check three ways of waiting one
// second, because the processor cannot check its own clock against itself. Then it chases the LEDs.
#include "leds.h"
#include "sleep.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xparameters.h"

// The name depends on the block design, so a program for one design should not invent it. XPAR_XGPIO_0
// is the first AXI GPIO of the hardware description, whatever it is called there.
#define LEDS XPAR_XGPIO_0_BASEADDR

#define PCAP_STATUS 0xFFCA3010u   // in the configuration unit (UG1087): bit 3 is the PL's DONE

static XGpio gpio;

static void wait_and_check(const char *name, void (*wait)(void)) {
    u32 before = leds_ms(&gpio);
    wait();
    xil_printf("%s: the PL counted %d ms\n", name, (int)leds_elapsed(before, leds_ms(&gpio)));
}
static void by_sleep(void) { sleep(1); }
static void by_msleep(void) { msleep(1000); }
static void by_usleep(void) { usleep(1000000); }

int main(void) {
    xil_printf("\n130 module 3: LEDs and a second clock\n");
    int status = leds_open(&gpio, LEDS);
    if (status != XST_SUCCESS) {
        xil_printf("no usable AXI GPIO at 0x%08x: status %d\n", (unsigned)LEDS, status);
        return 1;
    }
    if (!(Xil_In32(PCAP_STATUS) >> 3 & 1)) {
        xil_printf("the PL is empty: load the bitstream first\n");
        return 1;
    }
    xil_printf("the PL is configured. If this is the last line, the block has no clock or is held in reset\n");
    xil_printf("switches %x, %d ms since reset\n", (unsigned)leds_switches(&gpio), (int)leds_ms(&gpio));
    wait_and_check("sleep(1)       ", by_sleep);
    wait_and_check("msleep(1000)   ", by_msleep);
    wait_and_check("usleep(1000000)", by_usleep);
    for (int i = 0; i < 20; i++) {
        leds_show(&gpio, 1u << i % 4, 255);
        msleep(100);
    }
    leds_show(&gpio, 0, 0);
    xil_printf("done\n");
    return 0;
}
