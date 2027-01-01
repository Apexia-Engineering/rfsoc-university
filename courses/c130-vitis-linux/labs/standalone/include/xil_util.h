// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#ifndef XIL_UTIL_H
#define XIL_UTIL_H
#include "xil_io.h"
#include "xstatus.h"
u32 Xil_WaitForEvent(u32 RegAddr, u32 EventMask, u32 Event, u32 Timeout);
#endif
