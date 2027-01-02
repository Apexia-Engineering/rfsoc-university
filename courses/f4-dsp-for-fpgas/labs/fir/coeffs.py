#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 3: the filter every structure in this lab implements.

    python3 coeffs.py            design it, quantize it, print what changed
    python3 coeffs.py --write    also write rtl/fir_pkg.vhd and rtl/fir_pkg.sv

A low-pass filter with a pass band to 0.1 fs and a stop band from 0.25 fs. The
coefficients are 16-bit integers that stand for H / 2**15.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
COEF_W = 16
DATA_W = 16


def design(taps: int = 16) -> tuple[np.ndarray, np.ndarray]:
    """(real coefficients, the integers the hardware uses). Both are symmetric."""
    h = signal.remez(taps, [0, 0.1, 0.25, 0.5], [1, 0], fs=1.0)
    h = (h + h[::-1]) / 2
    return h, np.rint(h * 2 ** (COEF_W - 1)).astype(int)


def out_width(h_int: np.ndarray) -> int:
    """Bits for the largest output there can be: every input at full scale with the worst signs."""
    worst = int(np.sum(np.abs(h_int))) << (DATA_W - 1)
    return worst.bit_length() + 1


def verilog(h: np.ndarray, out_w: int) -> str:
    words = ", ".join(f"16'h{int(v) & 0xFFFF:04X}" for v in h[::-1])
    return f"""// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_pkg: written by coeffs.py. Coefficient k is H[16*k +: 16], a signed 16-bit
// number that stands for its value divided by 2**15.
package fir_pkg;
  localparam int N = {len(h)};        // taps
  localparam int OUT_W = {out_w};    // wide enough for the worst input there is
  localparam logic [16*N-1:0] H = {{{words}}};
endpackage
"""


def vhdl(h: np.ndarray, out_w: int) -> str:
    words = ", ".join(str(int(v)) for v in h)
    return f"""-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_pkg: written by coeffs.py. Each coefficient is a signed 16-bit number that
-- stands for its value divided by 2**15.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package fir_pkg is

  constant N     : positive := {len(h)}; -- taps
  constant OUT_W : positive := {out_w}; -- wide enough for the worst input there is

  type int_array is array (natural range <>) of integer;

  type sample_array is array (natural range <>) of signed(15 downto 0);

  type pre_array is array (natural range <>) of signed(16 downto 0);

  type prod_array is array (natural range <>) of signed(32 downto 0);

  type sum_array is array (natural range <>) of signed(OUT_W - 1 downto 0);

  constant H : int_array(0 to N - 1) :=
  (
    {words}
  );

end package fir_pkg;
"""


def stopband_db(h: np.ndarray) -> float:
    _, r = signal.freqz(h, worN=np.linspace(0.25, 0.5, 2048), fs=1.0)
    return float(20 * np.log10(np.max(np.abs(r)) / abs(np.sum(h))))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    h, hi = design()
    print("H =", [int(v) for v in hi])
    print(f"sum of H = {hi.sum()} ({hi.sum() / 2**15:.4f}), sum of |H| = {np.abs(hi).sum()} ({np.abs(hi).sum() / 2**15:.4f})")
    print(f"output width: {out_width(hi)} bits")
    print(f"stop band: {stopband_db(h):.1f} dB in double precision, {stopband_db(hi):.1f} dB with 16-bit coefficients")
    if args.write:
        (HERE / "rtl/fir_pkg.sv").write_text(verilog(hi, out_width(hi)))
        (HERE / "rtl/fir_pkg.vhd").write_text(vhdl(hi, out_width(hi)))
        print("wrote rtl/fir_pkg.sv and rtl/fir_pkg.vhd")


if __name__ == "__main__":
    main()
