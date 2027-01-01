/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Counts a timer's interrupts through UIO:   timer /dev/uio0 ack|noack
 *
 * The timer is the Cadence TTC that every Zynq UltraScale+ has. Reading its ISR register clears the
 * cause of the interrupt. With "noack" the program does not, as a driver with that bug would.
 */
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

enum { CLK = 0x00 / 4, CTRL = 0x0c / 4, INTERVAL = 0x24 / 4, ISR = 0x54 / 4, IER = 0x60 / 4 };

static double now(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	int ack = argc < 3 || strcmp(argv[2], "noack");
	int fd = open(argc > 1 ? argv[1] : "/dev/uio0", O_RDWR);
	volatile uint32_t *r = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	uint32_t first = 0, n = 0, one = 1;
	double begin;

	if (fd < 0 || r == MAP_FAILED) {
		perror("timer");
		return 1;
	}
	r[CTRL] = 0x21;				/* stopped */
	(void)r[ISR];
	r[CLK] = 1 | 9 << 1;			/* 100 MHz / 1024 */
	r[INTERVAL] = 976;			/* 100 times a second */
	r[IER] = 1;
	r[CTRL] = 0x32;				/* interval mode, run */
	begin = now();
	while (now() - begin < 3) {
		struct pollfd p = { fd, POLLIN, 0 };

		if (ack)
			(void)r[ISR];
		if (write(fd, &one, 4) != 4)	/* the kernel switched the interrupt off. On again */
			return 1;
		if (poll(&p, 1, 1000) != 1 || read(fd, &n, 4) != 4) {
			printf("no interrupt in 1 s. The timer itself says: ISR 0x%x\n", r[ISR]);
			break;
		}
		if (!first)
			first = n;
	}
	printf("%s: %u interrupts in %.1f s\n", ack ? "ack" : "noack", n - first, now() - begin);
	r[CTRL] = 0x21;
	r[IER] = 0;
	(void)r[ISR];
	return 0;
}
