/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Start the RFSoC 4x2's clock chips from a program: one LMK04828, then two LMX2594.
 * Words are 24 bits for both chips, but the fields differ:
 *   LMK04828: read bit, two zeros, 13-bit address, 8-bit data   (TI SNAS605, 9.5)
 *   LMX2594:  read bit, 7-bit address, 16-bit data              (TI SNAS696, 7.5)
 */
#ifndef CLOCKUP_H
#define CLOCKUP_H

#include <stddef.h>
#include <stdint.h>

/* How to reach the chips. board/linux_spi.c is the real one, sim/board.c the simulated one. */
struct spi_bus {
	/* Shift three bytes out to chip select `cs` and three bytes in. 0, or -1 for an error. */
	int (*transfer)(void *ctx, int cs, const uint8_t out[3], uint8_t in[3]);
	void (*sleep_ms)(void *ctx, unsigned ms);
	void *ctx;
};

/* Chip selects on the RFSoC 4x2, from its schematic: MIO 3, 2 and 1. */
enum { CS_LMK = 0, CS_LMX_ADC = 1, CS_LMX_DAC = 2 };

enum clk_result {
	CLK_OK = 0,
	CLK_SPI_ERROR,		/* the transfer itself failed: no such device, no permission */
	CLK_NO_LMK,		/* nobody answers as an LMK04828 */
	CLK_LMK_UNLOCKED,
	CLK_NO_LMX,		/* a synthesizer does not give back what was written */
	CLK_LMX_UNLOCKED,
};

struct clk_plan {
	const uint32_t *lmk;	/* words from TICS Pro, in file order */
	size_t lmk_count;
	const uint32_t *lmx;	/* R112 first, R0 last: 113 words */
	size_t lmx_count;
	unsigned lock_timeout_ms;
};

struct clk_report {
	int cs;			/* the chip select that failed, or -1 */
	unsigned waited_ms;	/* spent waiting for lock */
	int on_reference;	/* 1: the LMK follows the 10 MHz. 0: it runs on its own crystal */
};

enum clk_result clocks_up(const struct spi_bus *bus, const struct clk_plan *plan, struct clk_report *report);
const char *clk_result_name(enum clk_result r);

#endif
