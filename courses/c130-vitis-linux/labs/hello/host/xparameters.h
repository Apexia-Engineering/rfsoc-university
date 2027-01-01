// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What a Vitis platform made from Real Digital's RFSoC 4x2 design says about the processor and its UART.
#ifndef XPARAMETERS_H
#define XPARAMETERS_H
#define XPAR_CPU_TIMESTAMP_CLK_FREQ 33333328U   // the board's 33.333 MHz crystal, undivided
#define XPAR_XUARTPS_NUM_INSTANCES 1
#define XPAR_XUARTPS_0_BASEADDR 0xFF010000U                 // UART1: the 4x2's console is not UART0
#endif
