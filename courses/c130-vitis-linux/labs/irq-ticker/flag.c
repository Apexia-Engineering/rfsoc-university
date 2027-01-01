// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smallest program that waits for an interrupt. A signal from the operating system plays the
// interrupt: it runs handler() in the middle of main(), and the compiler cannot see that coming.
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

#ifdef WITH_VOLATILE
static volatile int arrived;
#else
static int arrived;
#endif

static void handler(int number) { (void)number; arrived = 1; }

int main(void) {
    signal(SIGALRM, handler);
    alarm(1);                 // the signal comes in one second
    while (!arrived) { }
    puts("it came");
    return 0;
}
