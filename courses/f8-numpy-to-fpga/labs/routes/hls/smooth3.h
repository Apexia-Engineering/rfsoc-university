// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#ifndef SMOOTH3_H
#define SMOOTH3_H

#include <cstdint>

const int BLOCK = 4;  // samples per call

void smooth3(const int8_t x[BLOCK], int8_t y[BLOCK]);

#endif
