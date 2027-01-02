/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * A user-space driver for the capstone's spectrum core, through Linux UIO.
 * Every function returns 0 or a positive count, or a negative errno value such as -ETIMEDOUT.
 */
#ifndef SPEC_UIO_H
#define SPEC_UIO_H

#include <stddef.h>
#include <stdint.h>

#define SPEC_BINS 4096

struct spec {
	volatile uint32_t *reg;		/* the register window, mapped */
	size_t size;
	int reg_fd;			/* mmap() goes here */
	int irq_fd;			/* read(), write() and poll() go here. With UIO: the same file */
	uint32_t count;			/* interrupts seen, as the kernel counts them */
};

/* Find the UIO device whose name is `name` or starts with "name@", open it and map it.
 * `sys` is "/sys/class/uio" and `dev` is "/dev", except in tests. */
int spec_open(struct spec *s, const char *name, const char *sys, const char *dev);

/* The part after open(): map `size` bytes and check that the core is there. */
int spec_attach(struct spec *s, int reg_fd, int irq_fd, size_t size);

/* One run of 2^avg_log2 frames: start it, sleep until the interrupt, copy the result.
 * Returns the STATUS register, so the caller sees the overflow and gap bits. */
int spec_run(struct spec *s, unsigned avg_log2, int timeout_ms, uint64_t power[SPEC_BINS]);

void spec_close(struct spec *s);

#endif
