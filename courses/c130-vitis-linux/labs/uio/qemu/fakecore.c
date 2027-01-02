/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Plays the spectrum core inside QEMU's model of a ZCU102, which has no PL. The registers are
 * 64 KB of DDR that the device tree keeps away from the kernel, and the interrupt comes from a
 * timer (TTC0) that the model does have. Start it before any driver:  fakecore <physical address> [slow]
 */
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include "spectrum_regs.h"

static volatile uint32_t *map(int fd, off_t where, size_t size)
{
	void *p = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, where);

	if (p == MAP_FAILED) {
		perror("fakecore: mmap");
		exit(1);
	}
	return p;
}

int main(int argc, char **argv)
{
	int fd = open("/dev/mem", O_RDWR | O_SYNC);
	volatile uint32_t *r, *ttc;
	unsigned run = 0;
	int slow = argc > 2;	/* notices a start late, so the old `done` is still there */

	if (fd < 0 || argc < 2)
		return 1;
	r = map(fd, strtol(argv[1], NULL, 0), 0x10000);
	ttc = map(fd, 0xff110000, 0x1000);
	for (unsigned i = 0; i < 0x10000 / 4; i++)
		r[i] = 0;
	ttc[0x0c / 4] = 0x21;			/* timer stopped */
	ttc[0x60 / 4] = 0;
	r[SPEC_REG_ID / 4] = SPEC_ID_VALUE;
	__sync_synchronize();
	for (;;) {
		if (r[SPEC_REG_CTRL / 4] & SPEC_CTRL_START) {
			uint32_t k = r[SPEC_REG_AVG_LOG2 / 4];
			struct timespec t = { 0, 13333L << k };		/* 13.33 us for each frame */

			ttc[0x60 / 4] = 0;			/* lower the line: irq = done */
			ttc[0x0c / 4] = 0x21;
			(void)ttc[0x54 / 4];
			r[SPEC_REG_STATUS / 4] = SPEC_STATUS_BUSY;
			r[SPEC_REG_CTRL / 4] = 0;
			nanosleep(&t, NULL);
			for (unsigned b = 0; b < SPEC_NFFT; b++) {
				uint64_t p = b == 949 ? 1ull << 54 : (1ull << 22) + b + run;	/* -12 dBFS at 1300 MHz */

				r[(SPEC_REG_POWER + 8 * b) / 4] = (uint32_t)p;
				r[(SPEC_REG_POWER + 8 * b) / 4 + 1] = (uint32_t)(p >> 32);
			}
			r[SPEC_REG_FRAMES / 4] = 1u << k;
			r[SPEC_REG_PEAK_BIN / 4] = 949;
			r[SPEC_REG_STATUS / 4] = SPEC_STATUS_DONE;
			__sync_synchronize();
			ttc[0x24 / 4] = 10;			/* raise it: the timer runs out at once */
			ttc[0x60 / 4] = 1;
			ttc[0x0c / 4] = 0x32;
			run++;
		}
		if (slow)
			usleep(100);
	}
}
