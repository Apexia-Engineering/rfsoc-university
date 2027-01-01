// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The R5's cycle counter. The boot code makes it count every 64th clock.
#ifndef XPMCOUNTER_H
#define XPMCOUNTER_H
#include "xpseudo_asm.h"
#define Xpm_ReadCycleCounterVal() ((u32)host_mfcp("PMCCNTR"))
#endif
