// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#ifndef XPLATFORM_INFO_H
#define XPLATFORM_INFO_H
#include "xil_types.h"
#define XPLAT_ZYNQ_ULTRA_MP 0x1   // the numbers AMD's file uses
#define XPLAT_ZYNQ 0x4
#define XPLAT_VERSAL 0x6U
u32 XGetPlatform_Info(void);
#endif
