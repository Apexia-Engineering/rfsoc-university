// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Checks for the host.   hello_host fixed VALUE DECIMALS     one number through print_fixed
//                        hello_host uart CLOCK_HZ BAUD       the dividers AMD's driver chooses
//                        hello_host printf                   what AMD's xil_printf makes of some formats
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bus.h"
#include "fixed.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xuartps.h"

XUartPs_Config XUartPs_ConfigTable[] = {{.Name = "xlnx,zynqmp-uart", .BaseAddress = XPAR_XUARTPS_0_BASEADDR, .InputClockHz = 100000000}, {.Name = NULL}};

static u32 reg[0x40];
static uint64_t uart_read(BusBlock *b, uint32_t o, int n) { (void)b; (void)n; return reg[o / 4]; }
static void uart_write(BusBlock *b, uint32_t o, int n, uint64_t v) {
    (void)b; (void)n;
    reg[o / 4] = (u32)v;
    if (o == XUARTPS_CR_OFFSET) reg[0] &= ~(XUARTPS_CR_TXRST | XUARTPS_CR_RXRST);   // the reset bits clear themselves
}
static BusBlock uart = {"uart1", XPAR_XUARTPS_0_BASEADDR, sizeof reg, uart_read, uart_write, NULL};

// The right answer comes from the C library, the other one from the function that runs on the board.
#pragma GCC diagnostic ignored "-Wformat"
#define SHOW(format, ...) do { printf("%-14s should be %-18s is ", #format, text(format, __VA_ARGS__)); \
                               xil_printf(format, __VA_ARGS__); printf("\n"); } while (0)
static const char *text(const char *format, ...) {
    static char line[64];
    va_list a;
    va_start(a, format);
    vsnprintf(line, sizeof line, format, a);
    va_end(a);
    return line;
}
static void formats(void) {
    SHOW("%d", -42);
    SHOW("%08x", 0xBEEF);
    SHOW("%5d|", 42);
    SHOW("%lu", 5000000000UL);
    SHOW("%d", 5000000000UL);
    SHOW("%.3f MHz", 33.333);
    SHOW("%d.%d", 33, 5);
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "printf")) { formats(); return 0; }
    if (argc < 4) return 2;
    if (!strcmp(argv[1], "fixed")) { print_fixed(strtoull(argv[2], NULL, 0), (unsigned)atoi(argv[3])); return 0; }
    bus_attach(&uart);
    XUartPs_Config cfg = *XUartPs_LookupConfig(XPAR_XUARTPS_0_BASEADDR);
    cfg.InputClockHz = (u32)atoi(argv[2]);
    XUartPs u;
    if (XUartPs_CfgInitialize(&u, &cfg, cfg.BaseAddress) != XST_SUCCESS || XUartPs_SetBaudRate(&u, (u32)atoi(argv[3])) != XST_SUCCESS) {
        printf("refused\n");
        return 1;
    }
    printf("%u %u\n", reg[XUARTPS_BAUDGEN_OFFSET / 4], reg[XUARTPS_BAUDDIV_OFFSET / 4]);
    return 0;
}
