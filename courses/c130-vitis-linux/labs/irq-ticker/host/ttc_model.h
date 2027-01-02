// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#ifndef TTC_MODEL_H
#define TTC_MODEL_H
#include "bus.h"
#include "xil_types.h"
#define MODEL_STORM 95            // exit code: the handler ran and ran, and the main program never got a turn
extern long model_handler_calls;  // how often the processor entered the handler
extern long model_expired;        // how often the timer really reached its interval
double model_seconds(void);
#endif
