/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Your file. As it stands it does what many start-up scripts do: it sends every word once and
 * reports success. Run `make test` to see what it misses, then fix it:
 *
 *   1. Ask the LMK who it is before you believe anything it says (LMK_LD2_PIN, then the ID).
 *   2. Do not touch a synthesizer before the LMK has locked.
 *   3. For each synthesizer: reset, release, the file, 10 ms, then R0 once more. Then read one
 *      register back, and wait for lock.
 *   4. Report whether PLL1 follows the 10 MHz reference.
 *   5. Leave every register as the file wants it, and say which chip failed.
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

enum clk_result clocks_up(const struct spi_bus *bus, const struct clk_plan *plan, struct clk_report *report)
{
	report->cs = -1;
	report->waited_ms = 0;
	report->on_reference = 1;
	for (size_t i = 0; i < plan->lmk_count; i++)
		if (send(bus, CS_LMK, plan->lmk[i]))
			return CLK_SPI_ERROR;
	for (int cs = CS_LMX_ADC; cs <= CS_LMX_DAC; cs++)
		for (size_t i = 0; i < plan->lmx_count; i++)
			if (send(bus, cs, plan->lmx[i]))
				return CLK_SPI_ERROR;
	return CLK_OK;
}
