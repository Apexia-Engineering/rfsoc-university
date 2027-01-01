/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Register map of the Tier 1 capstone spectrum analyzer, for C and C++.
 * The same numbers as capstone/model/regs.py; a test keeps the two in step.
 */
#ifndef SPECTRUM_REGS_H
#define SPECTRUM_REGS_H

#define SPEC_REG_ID        0x0000u /* read: SPEC_ID_VALUE */
#define SPEC_REG_CTRL      0x0004u /* write: SPEC_CTRL_ bits. Reads 0 */
#define SPEC_REG_AVG_LOG2  0x0008u /* read/write: k, 0 to 16. A run averages 2^k frames */
#define SPEC_REG_STATUS    0x000Cu /* read: SPEC_STATUS_ bits */
#define SPEC_REG_FRAMES    0x0010u /* read: frames averaged so far in this run */
#define SPEC_REG_PEAK_BIN  0x0014u /* read: bin with the most power in the last finished run */
#define SPEC_REG_POWER     0x1000u /* read: 4096 x 64-bit averaged power, bin 0 first, low word first */

#define SPEC_ID_VALUE      0x53504543u /* "SPEC" */

#define SPEC_CTRL_START    (1u << 0) /* start a run. Ignored while busy */
#define SPEC_CTRL_RESET    (1u << 1) /* stop any run, clear done, FRAMES, PEAK_BIN and both seen bits */

#define SPEC_STATUS_BUSY     (1u << 0)
#define SPEC_STATUS_DONE     (1u << 1)
#define SPEC_STATUS_OVERFLOW (1u << 2) /* I or Q at the end of its range here, not in the ADC. Sticky until reset */
#define SPEC_STATUS_GAP      (1u << 3) /* sticky until reset */

#define SPEC_NFFT          4096u
#define SPEC_AVG_LOG2_MAX  16u
#define SPEC_POWER_FRAC    16u       /* averaged power is unsigned Q48.16 */

#endif
