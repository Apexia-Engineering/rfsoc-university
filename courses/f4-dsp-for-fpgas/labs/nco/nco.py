#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 5: a bit-true NCO model and its spurs.

    python3 nco.py                       the spur table and the dither comparison
    python3 nco.py --tune 307.2 12.5     tuning word for 12.5 MHz at 307.2 MSPS
    python3 nco.py --raster              the largest spur on eight neighbouring channels
    python3 nco.py --write               write rtl/quarter_sine.vhd and .sv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PHASE_W = 32   # phase accumulator
ADDR_W = 10    # phase bits that reach the table
OUT_W = 16


def quarter_table(addr_w: int = ADDR_W, out_w: int = OUT_W) -> np.ndarray:
    """First quarter of a sine, sampled half a step off the axis so it mirrors exactly."""
    n = 1 << (addr_w - 2)
    return np.rint((2 ** (out_w - 1) - 1) * np.sin(2 * np.pi * (np.arange(n) + 0.5) / (1 << addr_w))).astype(np.int64)


def lookup(phase: np.ndarray, addr_w: int = ADDR_W, out_w: int = OUT_W) -> tuple[np.ndarray, np.ndarray]:
    """(cos, sin) for addr_w-bit phases, through the quarter table, as the hardware does it."""
    table = quarter_table(addr_w, out_w)
    quarter = 1 << (addr_w - 2)

    def sine(p: np.ndarray) -> np.ndarray:
        p = p & ((1 << addr_w) - 1)
        quadrant, index = p >> (addr_w - 2), p & (quarter - 1)
        index = np.where(quadrant & 1, quarter - 1 - index, index)   # quadrants 1 and 3 run backwards
        return np.where(quadrant & 2, -table[index], table[index])   # quadrants 2 and 3 are negative

    return sine(phase + quarter), sine(phase)


def nco(n: int, ftw: int, addr_w: int = ADDR_W, out_w: int = OUT_W, dither: bool = False, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """n samples of (cos, sin). ftw is the 32-bit tuning word: f = ftw * fs / 2**32."""
    acc = (np.arange(n, dtype=np.uint64) * np.uint64(ftw)) & np.uint64(0xFFFFFFFF)
    drop = PHASE_W - addr_w
    if dither:  # add a random value below the table's last bit before cutting
        acc = (acc + np.random.default_rng(seed).integers(0, 1 << drop, n, dtype=np.uint64)) & np.uint64(0xFFFFFFFF)
    return lookup((acc >> np.uint64(drop)).astype(np.int64), addr_w, out_w)


def tuning_word(fs: float, f: float) -> tuple[int, float]:
    """(tuning word, the frequency it really gives). Negative frequencies wrap, as they should."""
    ftw = int(round(f / fs * 2**PHASE_W)) % 2**PHASE_W
    signed = ftw - 2**PHASE_W if ftw >= 2 ** (PHASE_W - 1) else ftw
    return ftw, signed * fs / 2**PHASE_W


def worst_spur(ftw: int, addr_w: int, out_w: int = OUT_W, dither: bool = False, n: int = 65536) -> float:
    """Largest line besides the tone, in dBc. ftw must be a multiple of 2**16, so that the
    65536-sample record holds a whole number of cycles and needs no window."""
    assert ftw % 2**16 == 0
    c, s = nco(n, ftw, addr_w, out_w, dither)
    power = np.abs(np.fft.fft(c + 1j * s)) ** 2
    k = ftw // 2**16
    tone, power[k] = power[k], 0
    return float(10 * np.log10(power.max() / tone))


def spur_rows(out_w: int = OUT_W) -> list[tuple[int, float, float, float]]:
    """(phase bits, -6.02 P, measured at a typical tuning word, measured at the worst one)."""
    rows = []
    for p in (8, 9, 10, 11, 12, 13):
        typical = worst_spur(6553 << 16, p, 18)
        # Worst case: exactly one bit is cut, so the error alternates and piles into few lines.
        odd = int(0.1 * 2 ** (p + 1)) | 1
        worst = worst_spur(odd << (PHASE_W - p - 1), p, 18)
        rows.append((p, -20 * np.log10(2) * p, typical, worst))
    return rows


def raster_rows(fs: float = 307.2e6, first: float = 70e6, step: float = 12.5e3, channels: int = 8) -> list[tuple[float, int, float]]:
    """(MHz, tuning word, largest spur in dBc) for neighbouring channels, with 12 phase bits and 18-bit output.

    These words do not fit the record, so the spectrum needs a window. A flat-top one (HFT116D) reads
    every line at its true level, wherever it falls between two bins.
    """
    n, k = 65536, np.arange(65536)
    terms = (1, -1.9575375, 1.4780705, -0.6367431, 0.1228389, -0.0066288)
    w = sum(a * np.cos(2 * np.pi * i * k / n) for i, a in enumerate(terms))
    rows = []
    for c in range(channels):
        f = first + c * step
        ftw, _ = tuning_word(fs, f)
        cos, sin = nco(n, ftw, 12, 18)
        level = np.abs(np.fft.fft((cos + 1j * sin) * w))
        top = int(level.argmax())
        rest = np.delete(level, np.arange(top - 8, top + 9) % n)
        rows.append((f / 1e6, ftw, float(20 * np.log10(rest.max() / level[top]))))
    return rows


def verilog(t: np.ndarray) -> str:
    w = ADDR_W - 2
    body = "\n".join(f"      {w}'d{i}: data <= {OUT_W - 1}'d{int(v)};" for i, v in enumerate(t))
    return f"""// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// quarter_sine: written by nco.py. The first quarter of a sine, {len(t)} entries of
// {OUT_W - 1} bits, sampled half a step off the axis. One clock of latency, so it can be a ROM.
module quarter_sine (
    input  logic clk,
    input  logic [{w - 1}:0] addr,
    output logic [{OUT_W - 2}:0] data
);
  always_ff @(posedge clk) begin
    case (addr)
{body}
    endcase
  end
endmodule
"""


def vhdl(t: np.ndarray) -> str:
    w = ADDR_W - 2
    body = ",\n".join(f"    {int(v)}" for v in t)
    return f"""-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- quarter_sine: written by nco.py. The first quarter of a sine, {len(t)} entries of
-- {OUT_W - 1} bits, sampled half a step off the axis. One clock of latency, so it can be a ROM.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity quarter_sine is
  port (
    clk  : in    std_logic;
    addr : in    unsigned({w - 1} downto 0);
    data : out   unsigned({OUT_W - 2} downto 0)
  );
end entity quarter_sine;

architecture rtl of quarter_sine is

  type table_t is array (0 to {len(t) - 1}) of natural range 0 to {2 ** (OUT_W - 1) - 1};

  constant TABLE : table_t :=
  (
{body}
  );

begin

  process (clk)
  begin

    if rising_edge(clk) then
      data <= to_unsigned(TABLE(to_integer(addr)), {OUT_W - 1});
    end if;

  end process;

end architecture rtl;
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tune", nargs=2, type=float, metavar=("FS", "F"), help="sample rate and frequency, both in MHz")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--raster", action="store_true")
    a = ap.parse_args()
    if a.raster:
        print("channel (MHz)   tuning word   largest spur")
        for f, ftw, spur in raster_rows():
            print(f"{f:13.4f}   0x{ftw:08X}    {spur:7.1f} dBc")
        return
    if a.write:
        (HERE / "rtl/quarter_sine.sv").write_text(verilog(quarter_table()))
        (HERE / "rtl/quarter_sine.vhd").write_text(vhdl(quarter_table()))
        print("wrote rtl/quarter_sine.sv and rtl/quarter_sine.vhd")
        return
    if a.tune:
        ftw, real = tuning_word(a.tune[0] * 1e6, a.tune[1] * 1e6)
        print(f"tuning word {ftw} (0x{ftw:08X}), frequency {real / 1e6:.9f} MHz, off by {real - a.tune[1] * 1e6:+.4f} Hz")
        return
    print("phase bits   -6.02 P   typical word   worst word   (largest spur, dBc; 18-bit output)")
    for p, rule, typical, worst in spur_rows():
        print(f"{p:10d}  {rule:8.1f}  {typical:13.1f}  {worst:11.1f}")
    plain, dithered = worst_spur(6553 << 16, ADDR_W), worst_spur(6553 << 16, ADDR_W, dither=True)
    print(f"\n{ADDR_W} phase bits, {OUT_W}-bit output: worst spur {plain:.1f} dBc, with phase dither {dithered:.1f} dBc")


if __name__ == "__main__":
    main()
