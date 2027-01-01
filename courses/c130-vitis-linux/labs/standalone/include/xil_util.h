// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#ifndef XIL_UTIL_H
#define XIL_UTIL_H
#include "xil_io.h"
#include "xstatus.h"
#define XIL_BUILD_VERSION(Major, Minor) ((((u32)Major) << 16U) | ((u32)Minor))
u32 Xil_WaitForEvent(u32 RegAddr, u32 EventMask, u32 Event, u32 Timeout);
#endif
