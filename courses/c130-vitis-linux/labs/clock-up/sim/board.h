/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 */
#ifndef BOARD_H
#define BOARD_H

#include "clockup.h"

#define LMK_REGS 0x2000u
#define LMX_REGS 128u
#define BOARD_LOG 1024u

enum fault { FAULT_NONE, FAULT_NO_SPI, FAULT_NOBODY, FAULT_LMK_DEAD, FAULT_DAC_LMX_DEAD, FAULT_NO_10MHZ };

struct board {
	enum fault fault;
	unsigned seed;
	long now_ms;
	uint8_t lmk[LMK_REGS];
	long lmk_start;			/* when PLL2 was given its N divider, or -1 */
	uint16_t lmx[2][LMX_REGS];
	long lmx_ok[2];			/* when a good calibration happened, or -1 */
	long lmx_since[2];		/* last change of any register but R0 */
	unsigned lmx_words[2];
	uint32_t log[BOARD_LOG];	/* every transfer: chip select in the top byte, then the word */
	uint32_t log_ms[BOARD_LOG];
	unsigned log_count;
};

void board_init(struct board *b, enum fault fault, unsigned seed);
int board_transfer(void *ctx, int cs, const uint8_t out[3], uint8_t in[3]);
void board_sleep(void *ctx, unsigned ms);
double lmk_out_mhz(const struct board *b);
double lmx_out_mhz(const struct board *b, int which);
int board_locked(const struct board *b, int cs);

#endif
