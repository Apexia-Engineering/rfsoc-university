#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 4: filter and keep every fourth sample, without computing the other three.

    python3 polyphase.py            design, check, print
    python3 polyphase.py --write    also write rtl/pfir_pkg.vhd and rtl/pfir_pkg.sv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
M = 4          # decimation
TAPS = 64      # a whole number of taps per phase: 16


def design() -> np.ndarray:
    """64 taps, pass band to 0.1 fs, stop band from 0.15 fs, as integers that stand for H / 2**15.

    After keeping one sample in four the output rate is 0.25 fs. What aliases into
    0 to 0.1 fs comes from above 0.15 fs, so that is where the stop band starts.
    """
    h = signal.remez(TAPS, [0, 0.1, 0.15, 0.5], [1, 0], weight=[1, 3], fs=1.0)
    return np.rint((h + h[::-1]) / 2 * 2**15).astype(np.int64)


def out_width(h: np.ndarray) -> int:
    return (int(np.sum(np.abs(h))) << 15).bit_length() + 1


def filter_then_drop(x: np.ndarray, h: np.ndarray, m: int = M) -> np.ndarray:
    """The obvious way: compute every output, then throw most of them away."""
    return np.convolve(x, h)[m - 1 : len(x) : m]


def polyphase(x: np.ndarray, h: np.ndarray, m: int = M) -> np.ndarray:
    """The same numbers with one multiply per tap per OUTPUT sample.

    Branch p holds coefficients h[p], h[p+m], h[p+2m] ... and sees only the input
    samples m-1-p, 2m-1-p ..., so each branch runs at the output rate.
    """
    blocks = len(x) // m
    y = np.zeros(blocks, dtype=np.int64)
    for p in range(m):
        y += np.convolve(x[m - 1 - p :: m], h[p::m])[:blocks]
    return y


def level_db(h: np.ndarray, lo: float, hi: float) -> tuple[float, float]:
    """(lowest, highest) response between two frequencies, in dB against a gain of 1."""
    f, r = signal.freqz(h / 2**15, worN=16384, fs=1.0)
    r = 20 * np.log10(np.abs(r[(f >= lo) & (f <= hi)]) + 1e-12)
    return float(r.min()), float(r.max())


def verilog(h: np.ndarray) -> str:
    rows = [", ".join(f"16'h{int(v) & 0xFFFF:04X}" for v in h[::-1][i : i + 8]) for i in range(0, len(h), 8)]
    return f"""// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pfir_pkg: written by polyphase.py. Coefficient k is H[16*k +: 16], a signed 16-bit
// number that stands for its value divided by 2**15.
package pfir_pkg;
  localparam int TAPS = {len(h)};
  localparam int OUT_W = {out_width(h)};
  localparam logic [16*TAPS-1:0] H = {{
    {(',' + chr(10) + '    ').join(rows)}
  }};
endpackage
"""


def vhdl(h: np.ndarray) -> str:
    return f"""-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- pfir_pkg: written by polyphase.py. Each coefficient is a signed 16-bit number that
-- stands for its value divided by 2**15.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package pfir_pkg is

  constant TAPS  : positive := {len(h)};
  constant OUT_W : positive := {out_width(h)};

  type int_array is array(natural range <>) of integer;

  constant H : int_array(0 to TAPS - 1) :=
  (
    {("," + chr(10) + "    ").join(str(int(v)) for v in h)}
  );

end package pfir_pkg;
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    h = design()
    x = np.random.default_rng(6).integers(-32768, 32768, 4096)
    same = np.array_equal(filter_then_drop(x, h), polyphase(x, h))
    lo, hi = level_db(h, 0, 0.1)
    print(f"{TAPS} taps, decimate by {M}: pass band ripple {hi - lo:.3f} dB, stop band {level_db(h, 0.15, 0.5)[1]:.1f} dB")
    print(f"filter then drop equals polyphase: {same}")
    print(f"multiplies per output sample: {TAPS * M} the obvious way, {TAPS} polyphase")
    if args.write:
        (HERE / "rtl/pfir_pkg.sv").write_text(verilog(h))
        (HERE / "rtl/pfir_pkg.vhd").write_text(vhdl(h))
        print("wrote rtl/pfir_pkg.sv and rtl/pfir_pkg.vhd")


if __name__ == "__main__":
    main()
