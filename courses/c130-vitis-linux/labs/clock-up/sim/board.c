/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * A model of the clock part of an RFSoC 4x2, seen from the SPI bus: one LMK04828, two LMX2594,
 * and the line that carries their answers. It models what a start-up program can get wrong:
 *
 *   - the data-out line has a pull-up, so nobody reads as all ones;
 *   - each chip drives that line from a pin that shows either read-back data or its lock signal;
 *   - the LMK needs time to lock, and its outputs are of no use before that;
 *   - a synthesizer calibrates once, when R0 is written with FCAL_EN = 1. If its input is not
 *     there yet, or the chip was programmed less than 10 ms ago, it may settle on a wrong band.
 *
 * The times are made up. The register meanings are from TI's data sheets.
 */
#include <stdlib.h>
#include <string.h>

#include "board.h"

#define LMK_LOCK_MS 40u
#define PLL1_LOCK_MS 200u
#define LMX_LOCK_MS 2u

static uint32_t lmk_default(unsigned reg)
{
	switch (reg) {		/* read-only identity */
	case 0x003: return 6;
	case 0x004: return 208;
	case 0x005: return 91;
	case 0x006: return 32;
	default: return 0;
	}
}

static void lmk_power_on(struct board *b)
{
	for (unsigned r = 0; r < LMK_REGS; r++)
		b->lmk[r] = (uint8_t)lmk_default(r);
	b->lmk[0x16E] = 2 << 3 | 6;
	b->lmk_start = -1;
}

void board_init(struct board *b, enum fault fault, unsigned seed)
{
	memset(b, 0, sizeof *b);
	b->fault = fault;
	b->seed = seed;
	b->lmx_ok[0] = b->lmx_ok[1] = -1;
	lmk_power_on(b);
}

/* PLL2: VCXO 160 MHz / R x P x N, then the divider of output 0, which feeds the synthesizers. */
double lmk_out_mhz(const struct board *b)
{
	const uint8_t *r = b->lmk;
	unsigned rdiv = (r[0x160] & 0x0F) << 8 | r[0x161];
	unsigned p = r[0x162] >> 5, n = (r[0x166] & 3) << 16 | r[0x167] << 8 | r[0x168];
	unsigned out = r[0x100] & 0x1F;

	if (!p)
		p = 8;
	if (!out)
		out = 32;
	if (!rdiv || !n)
		return 0;
	return 160.0 / rdiv * p * n / out;
}

static int pll1_locked(const struct board *b)
{
	return b->fault != FAULT_NO_10MHZ && b->lmk_start >= 0 && b->now_ms - b->lmk_start >= (long)PLL1_LOCK_MS;
}

static int lmk_locked(const struct board *b)
{
	return b->fault != FAULT_LMK_DEAD && b->lmk_start >= 0 && b->now_ms - b->lmk_start >= (long)LMK_LOCK_MS;
}

/* fin x doubler x multiplier / pre-divider / R, x N, / channel divider */
double lmx_out_mhz(const struct board *b, int which)
{
	static const unsigned chdiv[] = { 2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 72, 96, 128, 192, 256, 384, 512, 768 };
	const uint16_t *r = b->lmx[which];
	unsigned dbl = r[9] >> 12 & 1, mult = r[10] >> 7 & 0x1F, rr = r[11] >> 4 & 0xFF, pre = r[12] & 0xFFF;
	unsigned n = (unsigned)(r[34] & 7) << 16 | r[36], cd = r[75] >> 6 & 0x1F;

	if (!rr || !pre || !mult || cd >= sizeof chdiv / sizeof *chdiv)
		return 0;
	return lmk_out_mhz(b) * (1 + dbl) * mult / pre / rr * n / chdiv[cd];
}

static int lmx_locked(const struct board *b, int which)
{
	return b->lmx_ok[which] >= 0 && b->now_ms - b->lmx_ok[which] >= (long)LMX_LOCK_MS &&
	       !(b->fault == FAULT_DAC_LMX_DEAD && which == 1);
}

static void lmx_write(struct board *b, int which, unsigned reg, unsigned value)
{
	uint16_t *r = b->lmx[which];

	if (reg == 0 && value & 2) {			/* RESET: registers go back, lock is lost */
		memset(r, 0, sizeof b->lmx[which]);
		b->lmx_ok[which] = -1;
		b->lmx_since[which] = b->now_ms;
		b->lmx_words[which] = 0;
		r[0] = (uint16_t)value;
		return;
	}
	r[reg] = (uint16_t)value;
	b->lmx_words[which]++;
	if (reg == 0 && value & 8) {			/* FCAL_EN: calibrate now, with what is there now */
		long settled = b->now_ms - b->lmx_since[which];
		int good = lmk_locked(b) && b->lmx_words[which] > 100;

		if (good && settled < 10)
			good = (b->seed++ % 3) != 0;	/* the fault that comes back one morning in three */
		b->lmx_ok[which] = good ? b->now_ms : -1;
	}
	if (reg != 0)
		b->lmx_since[which] = b->now_ms;
}

static void note(struct board *b, int cs, uint32_t word)
{
	if (b->log_count < BOARD_LOG)
		b->log[b->log_count] = (uint32_t)cs << 24 | word;
	b->log_ms[b->log_count < BOARD_LOG ? b->log_count : BOARD_LOG - 1] = (uint32_t)b->now_ms;
	b->log_count++;
}

int board_transfer(void *ctx, int cs, const uint8_t out[3], uint8_t in[3])
{
	struct board *b = ctx;
	uint32_t word = (uint32_t)out[0] << 16 | (uint32_t)out[1] << 8 | out[2], data = 0;
	int lock, readback;

	memset(in, 0xFF, 3);				/* the pull-up */
	if (b->fault == FAULT_NO_SPI)
		return -1;
	if (cs < 0 || cs > 2)
		return 0;
	note(b, cs, word);
	if (b->fault == FAULT_NOBODY)
		return 0;
	if (cs == CS_LMK) {
		unsigned reg = word >> 8 & 0x1FFF;

		if (!(out[0] & 0x80)) {
			if (reg == 0 && word & 0x80)
				lmk_power_on(b);
			else if (reg < LMK_REGS && !(reg >= 3 && reg <= 6))
				b->lmk[reg] = (uint8_t)word;
			if (reg == 0x168)
				b->lmk_start = b->now_ms;
			return 0;
		}
		data = reg < LMK_REGS ? b->lmk[reg] : 0;
		switch (b->lmk[0x16E] >> 3) {
		case 1: readback = 0; lock = pll1_locked(b); break;
		case 2: readback = 0; lock = lmk_locked(b); break;
		case 7: readback = 1; lock = 0; break;
		default: readback = 0; lock = 0; break;
		}
	} else {
		int which = cs - CS_LMX_ADC;
		unsigned reg = word >> 16 & 0x7F;

		if (!(out[0] & 0x80)) {
			lmx_write(b, which, reg, word & 0xFFFF);
			return 0;
		}
		data = b->lmx[which][reg];
		readback = !(b->lmx[which][0] & 4);
		lock = lmx_locked(b, which);
	}
	if (readback) {
		in[0] = 0;
		in[1] = (uint8_t)(data >> 8);
		in[2] = (uint8_t)data;
	} else if (!lock) {
		memset(in, 0, 3);
	}
	return 0;
}

void board_sleep(void *ctx, unsigned ms)
{
	((struct board *)ctx)->now_ms += ms;
}

int board_locked(const struct board *b, int cs)
{
	return cs == CS_LMK ? lmk_locked(b) : lmx_locked(b, cs - CS_LMX_ADC);
}
