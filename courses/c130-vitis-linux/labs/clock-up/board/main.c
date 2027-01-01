/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 *   clockup /dev/spidev1 LMK04828_245.76.txt LMX2594_491.52.txt      on the board
 *   clockup --sim none   LMK04828_245.76.txt LMX2594_491.52.txt      on the model
 *
 * After --sim: none, no-spi, nobody, lmk-dead, dac-lmx-dead or no-10mhz.
 * The files are TICS Pro exports: one hexadecimal word per line, 0x......, in sending order.
 * Exit status: 0 only if every chip answers and is locked.
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../sim/board.h"
#include "clockup.h"
#include "linux_spi.h"

static size_t load(const char *path, uint32_t *words, size_t room)
{
	FILE *f = fopen(path, "r");
	char line[128];
	size_t n = 0;

	if (!f) {
		perror(path);
		exit(2);
	}
	while (fgets(line, sizeof line, f) && n < room) {
		char *x = strstr(line, "0x");

		if (x)
			words[n++] = (uint32_t)strtoul(x, NULL, 16) & 0xFFFFFF;
	}
	fclose(f);
	return n;
}

int main(int argc, char **argv)
{
	static const char *const faults[] = { "none", "no-spi", "nobody", "lmk-dead", "dac-lmx-dead", "no-10mhz" };
	static const char *const chip[] = { "LMK04828", "LMX2594 for the ADC tiles", "LMX2594 for the DAC tiles" };
	static struct board board;
	static uint32_t lmk[512], lmx[256];
	struct spidev dev;
	struct spi_bus bus = { board_transfer, board_sleep, &board };
	struct clk_plan plan = { lmk, 0, lmx, 0, 2000 };
	struct clk_report report;
	enum clk_result r;
	int sim = argc == 5 && !strcmp(argv[1], "--sim");

	if (!sim && argc != 4) {
		fprintf(stderr, "usage: clockup /dev/spidevB lmk.txt lmx.txt | clockup --sim FAULT lmk.txt lmx.txt\n");
		return 2;
	}
	if (sim) {
		size_t f = 0;

		while (f < 6 && strcmp(faults[f], argv[2]))
			f++;
		if (f == 6) {
			fprintf(stderr, "no such fault: %s\n", argv[2]);
			return 2;
		}
		board_init(&board, (enum fault)f, 0);
	} else {
		if (spidev_open(&dev, argv[1]))
			return 2;
		bus = (struct spi_bus){ spidev_transfer, spidev_sleep, &dev };
	}
	plan.lmk_count = load(argv[argc - 2], lmk, 512);
	plan.lmx_count = load(argv[argc - 1], lmx, 256);
	if (plan.lmx_count != 113)
		fprintf(stderr, "warning: %zu words for the LMX2594, expected 113 (R112 to R0)\n", plan.lmx_count);

	r = clocks_up(&bus, &plan, &report);
	printf("%s%s%s\n", report.cs >= 0 ? chip[report.cs] : "", report.cs >= 0 ? ": " : "", clk_result_name(r));
	if (r == CLK_OK)
		printf("waited %u ms for lock; the LMK %s\n", report.waited_ms,
		       report.on_reference ? "follows the 10 MHz reference"
					   : "does NOT follow the 10 MHz reference: it runs on its own crystal");
	if (sim)
		printf("model: LMK output 0 at %.2f MHz, synthesizers at %.2f and %.2f MHz, %u transfers\n",
		       lmk_out_mhz(&board), lmx_out_mhz(&board, 0), lmx_out_mhz(&board, 1), board.log_count);
	return r == CLK_OK ? 0 : 1;
}
