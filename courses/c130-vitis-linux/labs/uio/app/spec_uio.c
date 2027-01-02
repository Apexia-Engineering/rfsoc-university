/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Your file. Finding and mapping the device is done. spec_run() is yours: two faults and one
 * bad habit are marked. Run `make test`.
 */
#include "spec_uio.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include "spectrum_regs.h"

#define WINDOW (SPEC_REG_POWER + SPEC_BINS * 8u)	/* the last byte that we read, plus one */

static uint32_t rd(const struct spec *s, uint32_t offset)
{
	return s->reg[offset / 4];
}

static void wr(const struct spec *s, uint32_t offset, uint32_t value)
{
	s->reg[offset / 4] = value;
}

static int first_line(const char *path, char *text, size_t room)
{
	FILE *f = fopen(path, "r");
	int ok = f && fgets(text, (int)room, f);

	if (f)
		fclose(f);
	if (ok)
		text[strcspn(text, "\n")] = 0;
	return ok ? 0 : -ENODEV;
}

int spec_attach(struct spec *s, int reg_fd, int irq_fd, size_t size)
{
	void *p;

	*s = (struct spec){ .reg_fd = reg_fd, .irq_fd = irq_fd, .size = size };
	if (size < WINDOW)
		return -ENOSPC;		/* the device tree's reg is too small for the power window */
	p = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, reg_fd, 0);
	if (p == MAP_FAILED)
		return -errno;
	s->reg = p;
	return rd(s, SPEC_REG_ID) == SPEC_ID_VALUE ? 0 : -ENXIO;
}

int spec_open(struct spec *s, const char *name, const char *sys, const char *dev)
{
	DIR *d = opendir(sys);
	size_t n = strlen(name);
	struct dirent *e;
	int r = -ENODEV;

	*s = (struct spec){ .reg_fd = -1, .irq_fd = -1 };
	while (d && r == -ENODEV && (e = readdir(d))) {
		char path[512], text[128];
		unsigned long long size = 0;
		int fd;

		if (strncmp(e->d_name, "uio", 3))
			continue;
		snprintf(path, sizeof path, "%s/%.32s/name", sys, e->d_name);
		if (first_line(path, text, sizeof text) || strncmp(text, name, n) || (text[n] && text[n] != '@'))
			continue;
		snprintf(path, sizeof path, "%s/%.32s/maps/map0/size", sys, e->d_name);
		if (first_line(path, text, sizeof text) || sscanf(text, "%llx", &size) != 1)
			continue;
		snprintf(path, sizeof path, "%s/%.32s", dev, e->d_name);
		fd = open(path, O_RDWR | O_CLOEXEC);
		r = fd < 0 ? -errno : spec_attach(s, fd, fd, (size_t)size);
	}
	if (d)
		closedir(d);
	return r;
}

/* Milliseconds left until `end`, never negative. */
static int left(const struct timespec *end)
{
	struct timespec t;
	long ms;

	clock_gettime(CLOCK_MONOTONIC, &t);
	ms = (end->tv_sec - t.tv_sec) * 1000 + (end->tv_nsec - t.tv_nsec) / 1000000;
	return ms > 0 ? (int)ms : 0;
}

int spec_run(struct spec *s, unsigned avg_log2, int timeout_ms, uint64_t power[SPEC_BINS])
{
	const uint32_t one = 1;
	struct timespec end;
	uint32_t status;

	if (avg_log2 > SPEC_AVG_LOG2_MAX)
		return -EINVAL;
	clock_gettime(CLOCK_MONOTONIC, &end);
	end.tv_sec += timeout_ms / 1000;
	end.tv_nsec += timeout_ms % 1000 * 1000000L;

	/* TODO. This polls. It burns a whole processor core while it waits, and on a board without
	 * the right interrupt you would never notice. Use the interrupt:
	 *
	 *   1. Start the run. Then read STATUS once: that makes sure the write has arrived, so
	 *      `done` of the last run is gone. (irq is the same wire as `done`.)
	 *   2. Write a 32-bit 1 to s->irq_fd: switch the interrupt on.
	 *   3. poll() s->irq_fd for left(&end) milliseconds, then read() the 32-bit count.
	 *   4. Look at STATUS. Not done? Then it was an old interrupt: go back to 2.
	 */
	(void)one;
	wr(s, SPEC_REG_CTRL, SPEC_CTRL_START);
	wr(s, SPEC_REG_AVG_LOG2, avg_log2);
	while (!((status = rd(s, SPEC_REG_STATUS)) & SPEC_STATUS_DONE))
		if (!left(&end))
			return -ETIMEDOUT;
	for (unsigned k = 0; k < SPEC_BINS; k++) {
		power[k] = rd(s, SPEC_REG_POWER + 8 * k);	/* TODO: each power is 64 bits, low word first */
	}
	return (int)status;
}

void spec_close(struct spec *s)
{
	if (s->reg)
		munmap((void *)s->reg, s->size);
	if (s->reg_fd >= 0)
		close(s->reg_fd);
	if (s->irq_fd >= 0 && s->irq_fd != s->reg_fd)
		close(s->irq_fd);
	*s = (struct spec){ .reg_fd = -1, .irq_fd = -1 };
}
