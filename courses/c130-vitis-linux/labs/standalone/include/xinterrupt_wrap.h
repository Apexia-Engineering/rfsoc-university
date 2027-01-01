// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The one function of the BSP's interrupt layer that the labs use. The lab's model defines it.
#ifndef XINTERRUPT_WRAP_H
#define XINTERRUPT_WRAP_H
#include "xil_types.h"
#include "xstatus.h"
#define XINTERRUPT_DEFAULT_PRIORITY 0xA0U
int XSetupInterruptSystem(void *DriverInstance, void *IntrHandler, u32 IntrId, UINTPTR IntcParent, u16 Priority);
#endif
