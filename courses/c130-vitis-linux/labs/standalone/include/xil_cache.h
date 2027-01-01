// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The cache functions of the standalone BSP. On the Cortex-A53 a flush and an invalidate of a range are
// the same function: clean every line, then drop it. AMD's header has the same #define. On the R5 they
// are two functions, and the length has another type.
#ifndef XIL_CACHE_H
#define XIL_CACHE_H
#include "xil_types.h"
#ifdef CORTEX_R5
void Xil_DCacheFlushRange(INTPTR adr, u32 len);
void Xil_DCacheInvalidateRange(INTPTR adr, u32 len);
#else
#define Xil_DCacheFlushRange Xil_DCacheInvalidateRange
void Xil_DCacheInvalidateRange(INTPTR adr, INTPTR len);
#endif
#endif
