// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#ifndef SLEEP_H
#define SLEEP_H
extern double slept_us;   // how long the program would have slept, in microseconds
int usleep(unsigned long useconds);
unsigned sleep(unsigned int seconds);
#endif
