/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * The real bus: Linux's spidev. Each chip select is a file, /dev/spidevB.0, .1 and .2.
 * Documentation/spi/spidev.rst in the kernel source describes the calls.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/spi/spidev.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#include "linux_spi.h"

int spidev_open(struct spidev *s, const char *prefix)
{
	for (int cs = 0; cs < 3; cs++) {
		char path[64];

		snprintf(path, sizeof path, "%s.%d", prefix, cs);
		s->fd[cs] = open(path, O_RDWR | O_CLOEXEC);
		if (s->fd[cs] < 0) {
			fprintf(stderr, "%s: %s\n", path, strerror(errno));
			return -1;
		}
	}
	return 0;
}

int spidev_transfer(void *ctx, int cs, const uint8_t out[3], uint8_t in[3])
{
	const struct spidev *s = ctx;
	struct spi_ioc_transfer t = {
		.tx_buf = (uintptr_t)out,
		.rx_buf = (uintptr_t)in,
		.len = 3,		/* speed and mode come from the device tree node */
		.bits_per_word = 8,
	};

	return ioctl(s->fd[cs], SPI_IOC_MESSAGE(1), &t) == 3 ? 0 : -1;
}

void spidev_sleep(void *ctx, unsigned ms)
{
	struct timespec t = { ms / 1000, (long)(ms % 1000) * 1000000L };

	(void)ctx;
	while (nanosleep(&t, &t) && errno == EINTR)
		;
}
