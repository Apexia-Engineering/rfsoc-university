/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 */
#include "clockup.h"

#define LMK_ID_TYPE	0x003	/* reads 6 */
#define LMK_ID_PROD_HI	0x004	/* reads 208 */
#define LMK_ID_PROD_LO	0x005	/* reads 91 */
#define LMK_LD2_PIN	0x16E	/* what the Status_LD2 pin shows */
#define LD2_IS_READBACK	0x3B	/* 7 << 3: SPI readback. 3: push-pull */
#define LD2_IS_PLL1	0x0B	/* 1 << 3: lock of PLL1, the one that follows the 10 MHz */

#define LMX_R0_FCAL_EN	(1u << 3)
#define LMX_R0_LD_SEL	(1u << 2)	/* MUXout pin: 0 is readback, 1 is lock detect */
#define LMX_R0_RESET	(1u << 1)
#define LMX_R_N		36	/* the N divider: a register that is never all ones or zero */

static int send(const struct spi_bus *bus, int cs, uint32_t word)
{
	uint8_t out[3] = { (uint8_t)(word >> 16), (uint8_t)(word >> 8), (uint8_t)word }, in[3];

	return bus->transfer(bus->ctx, cs, out, in);
}

static int ask(const struct spi_bus *bus, int cs, uint32_t word, uint32_t *answer)
{
	uint8_t out[3] = { (uint8_t)(0x80 | word >> 16), (uint8_t)(word >> 8), (uint8_t)word }, in[3];

	if (bus->transfer(bus->ctx, cs, out, in))
		return -1;
	*answer = (uint32_t)in[1] << 8 | in[2];
	return 0;
}

static int lmk_read(const struct spi_bus *bus, unsigned reg, uint32_t *value)
{
	if (ask(bus, CS_LMK, (uint32_t)reg << 8, value))
		return -1;
	*value &= 0xFF;
	return 0;
}

static uint32_t file_word(const uint32_t *words, size_t count, unsigned shift, unsigned reg)
{
	uint32_t found = 0;

	for (size_t i = 0; i < count; i++)
		if (words[i] >> shift == reg)
			found = words[i];
	return found;
}

/* While the data-out pin is set to lock detect, a read returns the lock signal 16 times over. */
static enum clk_result wait_lock(const struct spi_bus *bus, int cs, unsigned timeout, unsigned *waited)
{
	uint32_t v;
	uint32_t mask = cs == CS_LMK ? 0xFF : 0xFFFF;

	for (unsigned t = 0;; t++) {
		if (ask(bus, cs, 0, &v))
			return CLK_SPI_ERROR;
		if ((v & mask) == mask) {
			*waited += t;
			return CLK_OK;
		}
		if (t >= timeout)
			return cs == CS_LMK ? CLK_LMK_UNLOCKED : CLK_LMX_UNLOCKED;
		bus->sleep_ms(bus->ctx, 1);
	}
}

static enum clk_result lmk_up(const struct spi_bus *bus, const struct clk_plan *p, struct clk_report *rep)
{
	uint32_t type, hi, lo, pin = file_word(p->lmk, p->lmk_count, 8, LMK_LD2_PIN);
	enum clk_result r;

	for (size_t i = 0; i < p->lmk_count; i++)
		if (send(bus, CS_LMK, p->lmk[i]))
			return CLK_SPI_ERROR;

	/* An empty bus reads all ones, and so does a locked chip. Prove first that it is our chip. */
	if (send(bus, CS_LMK, LMK_LD2_PIN << 8 | LD2_IS_READBACK) ||
	    lmk_read(bus, LMK_ID_TYPE, &type) || lmk_read(bus, LMK_ID_PROD_HI, &hi) ||
	    lmk_read(bus, LMK_ID_PROD_LO, &lo) ||
	    send(bus, CS_LMK, pin))
		return CLK_SPI_ERROR;
	if (type != 6 || hi != 208 || lo != 91)
		return CLK_NO_LMK;
	r = wait_lock(bus, CS_LMK, p->lock_timeout_ms, &rep->waited_ms);
	if (r != CLK_OK)
		return r;

	/* PLL2 locks to the board's own oscillator even if the 10 MHz is missing. PLL1 is the one
	 * that follows the 10 MHz. It is slow on purpose, and the board works without it. */
	if (send(bus, CS_LMK, LMK_LD2_PIN << 8 | LD2_IS_PLL1))
		return CLK_SPI_ERROR;
	r = wait_lock(bus, CS_LMK, p->lock_timeout_ms, &rep->waited_ms);
	rep->on_reference = r == CLK_OK;
	if (r == CLK_SPI_ERROR || send(bus, CS_LMK, pin))
		return CLK_SPI_ERROR;
	return CLK_OK;
}

static enum clk_result lmx_up(const struct spi_bus *bus, int cs, const struct clk_plan *p, unsigned *waited)
{
	uint32_t r0 = file_word(p->lmx, p->lmx_count, 16, 0), back;
	uint32_t want = file_word(p->lmx, p->lmx_count, 16, LMX_R_N) & 0xFFFF;

	if (send(bus, cs, LMX_R0_RESET) || send(bus, cs, 0))
		return CLK_SPI_ERROR;
	for (size_t i = 0; i < p->lmx_count; i++)
		if (send(bus, cs, p->lmx[i]))
			return CLK_SPI_ERROR;
	bus->sleep_ms(bus->ctx, 10);		/* TI: let it settle before the calibration that counts */

	/* Read one register back, with the calibration bit off so that this does not start one. */
	if (send(bus, cs, r0 & ~(LMX_R0_FCAL_EN | LMX_R0_LD_SEL)) ||
	    ask(bus, cs, LMX_R_N << 16, &back) ||
	    send(bus, cs, r0 | LMX_R0_FCAL_EN | LMX_R0_LD_SEL))
		return CLK_SPI_ERROR;
	if (back != want)
		return CLK_NO_LMX;
	return wait_lock(bus, cs, p->lock_timeout_ms, waited);
}

enum clk_result clocks_up(const struct spi_bus *bus, const struct clk_plan *plan, struct clk_report *report)
{
	static const int order[] = { CS_LMK, CS_LMX_ADC, CS_LMX_DAC };	/* upstream first */

	report->cs = -1;
	report->waited_ms = 0;
	report->on_reference = 0;
	for (size_t i = 0; i < sizeof order / sizeof *order; i++) {
		int cs = order[i];
		enum clk_result r = cs == CS_LMK ? lmk_up(bus, plan, report)
						 : lmx_up(bus, cs, plan, &report->waited_ms);
		if (r != CLK_OK) {
			report->cs = cs;
			return r;
		}
	}
	return CLK_OK;
}
