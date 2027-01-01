/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 *   specread [-k AVG_LOG2] [-n RUNS] [-f NAME]       on the board, as root
 *
 * Runs the spectrum core through UIO and prints one line for each run.
 */
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "spec_uio.h"
#include "spectrum_regs.h"

static double now_ms(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

static const char *why(int r)
{
	switch (r) {
	case -ENODEV: return "no UIO device has that name. Is the driver loaded, with of_id, and the node in the tree?";
	case -ENOSPC: return "the mapping is smaller than the register window. Check reg in the device tree";
	case -ENXIO: return "something answers, and it is not the spectrum core: the ID is wrong";
	case -ETIMEDOUT: return "no interrupt came. Check the number in the device tree and /proc/interrupts";
	default: return strerror(-r);
	}
}

int main(int argc, char **argv)
{
	static uint64_t power[SPEC_BINS];
	const char *name = "spectrum";
	unsigned k = 8, runs = 4;
	struct spec s;
	int opt, r;

	while ((opt = getopt(argc, argv, "k:n:f:")) != -1) {
		if (opt == 'k')
			k = (unsigned)atoi(optarg);
		else if (opt == 'n')
			runs = (unsigned)atoi(optarg);
		else if (opt == 'f')
			name = optarg;
		else
			return 2;
	}
	r = spec_open(&s, name, "/sys/class/uio", "/dev");
	if (r) {
		fprintf(stderr, "%s: %s\n", name, why(r));
		return 1;
	}
	for (unsigned i = 0; i < runs; i++) {
		double t = now_ms();
		unsigned top = 0;

		r = spec_run(&s, k, 5000, power);
		if (r < 0) {
			fprintf(stderr, "run %u: %s\n", i, why(r));
			return 1;
		}
		for (unsigned b = 1; b < SPEC_BINS; b++)
			if (power[b] > power[top])
				top = b;
		/* 0 dBFS is 2^58, and a Hann window halves a tone, which the format already counts. */
		printf("run %u: %7.2f ms, interrupt %u, STATUS 0x%x, peak bin %u, %.2f dBFS\n", i, now_ms() - t,
		       s.count, r, top, power[top] ? 10 * log10((double)power[top]) - 580 * log10(2) : -999.0);
	}
	spec_close(&s);
	return 0;
}
