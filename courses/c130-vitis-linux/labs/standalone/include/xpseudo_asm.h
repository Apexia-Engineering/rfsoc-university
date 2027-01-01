// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// On the chip mfcp and mtcp read and write a system register of the processor. Here the host program
// of the lab answers.
#ifndef XPSEUDO_ASM_H
#define XPSEUDO_ASM_H
#include "xil_types.h"
u64 host_mfcp(const char *name);
void host_mtcp(const char *name, u64 value);
#define mfcp(reg) host_mfcp(#reg)
#define mtcp(reg, val) host_mtcp(#reg, (val))
#endif
