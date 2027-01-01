// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The cache functions, with the prototypes of the Cortex-A53 BSP. On that processor a flush and an
// invalidate of a range are the same function: clean every line, then drop it. AMD's header says so too.
#ifndef XIL_CACHE_H
#define XIL_CACHE_H
#include "xil_types.h"
#define Xil_DCacheFlushRange Xil_DCacheInvalidateRange
void Xil_DCacheInvalidateRange(INTPTR adr, INTPTR len);
#endif
