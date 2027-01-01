/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 */
#include "clockup.h"

const char *clk_result_name(enum clk_result r)
{
	static const char *const text[] = {
		"all three chips are programmed, answering and locked",
		"the SPI transfer failed",
		"nothing answers as an LMK04828",
		"the LMK04828 does not lock",
		"a synthesizer does not give back what was written",
		"a synthesizer does not lock",
	};

	return (unsigned)r < sizeof text / sizeof *text ? text[r] : "?";
}
