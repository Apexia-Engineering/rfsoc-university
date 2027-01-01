/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 */
#ifndef LINUX_SPI_H
#define LINUX_SPI_H
#include <stdint.h>

struct spidev { int fd[3]; };

int spidev_open(struct spidev *s, const char *prefix);	/* "/dev/spidev1" */
int spidev_transfer(void *ctx, int cs, const uint8_t out[3], uint8_t in[3]);
void spidev_sleep(void *ctx, unsigned ms);

#endif
