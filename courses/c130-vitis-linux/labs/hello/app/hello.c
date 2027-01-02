// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The bare-metal program of 130 module 2. It says where it runs and how fast its clock is, and then it
// prints one line per second, so that you can check that clock against your own watch.
#include "fixed.h"
#include "sleep.h"
#include "xil_printf.h"
#include "xiltimer.h"      // XTime_GetTime. Older examples include xtime_l.h, which newer BSPs do not install
#include "xpseudo_asm.h"

int main(void) {
    xil_printf("\n130 module 2: hello from the Cortex-A53\n");
    xil_printf("exception level %d, program at 0x%lx\n", (int)(mfcp(currentEL) >> 2 & 3), (u64)(UINTPTR)main);
    xil_printf("the system counter runs at ");
    print_fixed(mfcp(CNTFRQ_EL0), 6);
    xil_printf(" MHz\n");

    XTime start, now;
    XTime_GetTime(&start);
    for (int s = 1; s <= 10; s++) {
        sleep(1);
        XTime_GetTime(&now);
        xil_printf("%d s by my clock: ", s);
        print_fixed((now - start) * 1000 / COUNTS_PER_SECOND, 3);
        xil_printf(" s\n");
    }
    xil_printf("done\n");
    return 0;
}
