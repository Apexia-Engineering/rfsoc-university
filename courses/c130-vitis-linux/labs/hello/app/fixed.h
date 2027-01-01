// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Numbers with a decimal point, for a printf that does not know them.
#ifndef FIXED_H
#define FIXED_H
#include "xil_types.h"

/** Print value / 10^decimals. print_fixed(33333328, 6) prints 33.333328. Up to 9 decimals. */
void print_fixed(u64 value, unsigned decimals);

#endif
