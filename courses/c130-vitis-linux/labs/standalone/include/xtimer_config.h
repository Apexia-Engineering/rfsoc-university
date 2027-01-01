// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What the BSP generator writes for the xiltimer library when you change nothing: sleep() and
// XTime_GetTime() use the processor's own counter.
#ifndef _XTIMER_CONFIG_H
#define _XTIMER_CONFIG_H
#include "xparameters.h"
#include "xpseudo_asm.h"
#define XTIMER_IS_DEFAULT_TIMER 1
#define XTIMER_NO_TICK_TIMER 1
#ifdef CORTEX_R5
#define XSLEEPTIMER_FREQ (XPAR_CPU_CORE_CLOCK_FREQ_HZ / 64)
#else
#define XSLEEPTIMER_FREQ XPAR_CPU_TIMESTAMP_CLK_FREQ
#endif
#define COUNTS_PER_SECOND XSLEEPTIMER_FREQ
#endif
