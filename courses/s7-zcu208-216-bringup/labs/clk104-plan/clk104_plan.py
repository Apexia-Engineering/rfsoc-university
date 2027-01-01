#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S7 module 5: read a CLK104 clock file, say what it makes, and switch the 10 MHz reference.

    python3 clk104_plan.py                         the base overlay's 245.76 and 491.52 MHz files
    python3 clk104_plan.py --lmk FILE --lmx FILE   any other pair of TICS Pro register files
    python3 clk104_plan.py --ppm 1 --rf 1000       what a reference error does to a tone
    python3 clk104_plan.py --board                 program the CLK104 and report every lock (on the board)
    python3 clk104_plan.py --board --external      the same, locked to 10 MHz on INPUT_REF_CLK (J11)

The register fields are from TI's LMK04828 and LMX2594 data sheets. Which input each clock pin
is wired to is from the block diagram in AMD UG1437. Needs only Python 3, except --board.
"""
from __future__ import annotations

import argparse
import math
import re
import sys

VCXO_MHZ = 160.0                                        # U3 on the CLK104
CLKIN = {0: "INPUT_REF_CLK, SMA J11", 1: "the on-board 10 MHz TCXO", 2: "the recovered clock from the PL"}
CLKIN_MHZ = {0: 10.0, 1: 10.0, 2: 156.25}
LMK_OUT = {0: "LMX2594 ADC (U5) input", 4: "LMX2594 DAC (U7) input", 6: "DAC tile reference, through the board connector",
           8: "PL clock", 12: "ADC tile reference, through the board connector"}
LMX_CHDIV = [2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 72, 96, 128, 192, 256, 384, 512, 768]
LMK_VCO = {0: (2370, 2630), 1: (2920, 3080)}            # tuning range of each VCO, MHz
LMX_VCO = (7500, 15000)

# The registers that decide the frequencies, as address: value, read from the two files that
# RFSoC-PYNQ installs for the ZCU208: LMK04828_245.76.txt and LMX2594_491.52.txt.
PYNQ_LMK = {0x100: 0x6A, 0x107: 0x03, 0x108: 0x6A, 0x10F: 0x30, 0x110: 0x6A, 0x117: 0x03, 0x118: 0x6A, 0x11F: 0x03,
            0x120: 0x74, 0x127: 0x33, 0x128: 0x6A, 0x12C: 0x22, 0x12F: 0x30, 0x130: 0x6A, 0x137: 0x03,
            0x138: 0x00, 0x139: 0x03, 0x13A: 0x01, 0x13B: 0x40, 0x13F: 0x02, 0x146: 0x18, 0x147: 0x1A, 0x150: 0x13,
            0x153: 0x00, 0x154: 0x7D, 0x155: 0x00, 0x156: 0x7D, 0x157: 0x03, 0x158: 0xC0, 0x159: 0x07, 0x15A: 0xD0,
            0x160: 0x00, 0x161: 0x19, 0x162: 0x44, 0x166: 0x00, 0x167: 0x00, 0x168: 0xC0, 0x16E: 0x1B}
PYNQ_LMX = {9: 0x0604, 10: 0x10D8, 11: 0x00A8, 12: 0x5001, 34: 0x0000, 36: 0x0140, 38: 0x0000, 39: 0x0001,
            42: 0x0000, 43: 0x0000, 44: 0x1FA0, 45: 0xC0DF, 46: 0x07FC, 75: 0x0940}


def read_tics(path: str) -> list[int]:
    """The register words of a TICS Pro text export, in order: 'R327  0x01471A' gives 0x01471A."""
    words = [int(m.group(1), 16) for m in (re.search(r"(0x[0-9A-Fa-f]+)", line) for line in open(path)) if m]
    if not words:
        raise ValueError(f"{path}: no register values found")
    return words


def lmk_registers(words: list[int]) -> dict[int, int]:
    """24-bit LMK words are a 16-bit address and 8 bits of data. The last write wins."""
    return {w >> 8: w & 0xFF for w in words}


def lmx_registers(words: list[int]) -> dict[int, int]:
    """24-bit LMX words are an 8-bit address and 16 bits of data."""
    return {w >> 16: w & 0xFFFF for w in words}


def decode_lmk(r: dict[int, int]) -> dict:
    mode = (r[0x147] >> 4) & 7
    r_div = {i: ((r[0x153 + 2 * i] & 0x3F) << 8) | r[0x154 + 2 * i] for i in range(3)}
    p = (r[0x162] >> 5) & 7 or 8
    doubler = 2 if r[0x162] & 1 else 1
    pll2_r = ((r[0x160] & 0xF) << 8) | r[0x161]
    pll2_n = ((r[0x166] & 3) << 16) | (r[0x167] << 8) | r[0x168]
    pd2 = VCXO_MHZ * doubler / pll2_r
    vco = pd2 * p * pll2_n
    sysref = vco / (((r[0x13A] & 0x1F) << 8) | r[0x13B])
    out = {}
    for x in range(0, 14, 2):
        base = 0x100 + 4 * x
        if r.get(base + 7, 0) & 7:                       # device clock format 0 is power-down
            out[x] = vco / ((r[base] & 0x1F) or 32)
    zero_delay = bool(r[0x13F] & 1) and bool(r[0x13F] & 8)
    feedback = VCXO_MHZ if not zero_delay else {0: out.get(6), 1: out.get(8), 2: sysref}.get((r[0x13F] >> 1) & 3)
    pll1_n = ((r[0x159] & 0x3F) << 8) | r[0x15A]
    return {"input": mode if mode < 3 else None,
            "input_mode": {3: "pin select", 4: "automatic"}.get(mode, "manual"),
            "auto_inputs": [i for i in range(3) if r[0x146] >> (3 + i) & 1],
            "pll1_pd_mhz": {i: CLKIN_MHZ[i] / r_div[i] for i in range(3)},
            "pll1_feedback_mhz": feedback / pll1_n, "zero_delay": zero_delay,
            "pll2_pd_mhz": pd2, "vco_mhz": vco, "vco_range": LMK_VCO[(r[0x138] >> 5) & 3],
            "sysref_mhz": sysref, "outputs": out, "holdover": bool(r[0x150] & 1),
            "lock_pin": (r[0x16E] >> 3) & 0x1F,
            "output_ref_mhz": (sysref if r[0x12C] & 0x20 else out.get(10)) if (r[0x12F] >> 4) & 7 else None}


def decode_lmx(r: dict[int, int], osc_mhz: float) -> dict:
    pd = osc_mhz * (2 if r[9] & 0x1000 else 1) * ((r[10] >> 7) & 0x1F) / ((r[12] & 0xFFF) * ((r[11] >> 4) & 0xFF))
    n = ((r[34] & 7) << 16) | r[36]
    num, den = (r[42] << 16) | r[43], (r[38] << 16) | r[39]
    vco = pd * (n + num / den)

    def port(mux: int, off: bool) -> float | None:
        return None if off else {0: vco / LMX_CHDIV[(r[75] >> 6) & 0x1F], 1: vco}.get(mux)

    return {"pd_mhz": pd, "vco_mhz": vco, "integer": num == 0,
            "A_mhz": port((r[45] >> 11) & 3, bool(r[44] & 0x40)), "B_mhz": port(r[46] & 3, bool(r[44] & 0x80))}


def whole(a: float, b: float) -> bool:
    return abs(a / b - round(a / b)) < 1e-9


def check(lmk: dict, lmx: dict, tile_msps: float = 4915.2, fabric_mhz: float = 307.2) -> list[str]:
    """Everything wrong with the plan, in words. An empty list means it holds together."""
    bad = []
    if not lmk["vco_range"][0] <= lmk["vco_mhz"] <= lmk["vco_range"][1]:
        bad.append(f"LMK VCO {lmk['vco_mhz']:g} MHz is outside {lmk['vco_range'][0]} to {lmk['vco_range'][1]} MHz")
    if not LMX_VCO[0] <= lmx["vco_mhz"] <= LMX_VCO[1]:
        bad.append(f"LMX VCO {lmx['vco_mhz']:g} MHz is outside {LMX_VCO[0]} to {LMX_VCO[1]} MHz")
    inputs = [lmk["input"]] if lmk["input"] is not None else lmk["auto_inputs"]
    for i in inputs:
        if abs(lmk["pll1_pd_mhz"][i] - lmk["pll1_feedback_mhz"]) > 1e-9:
            bad.append(f"PLL1 cannot lock to CLKin{i}: {1000 * lmk['pll1_pd_mhz'][i]:g} kHz against "
                       f"{1000 * lmk['pll1_feedback_mhz']:g} kHz at its phase detector")
    if lmk["sysref_mhz"] >= 10:
        bad.append(f"SYSREF {lmk['sysref_mhz']:g} MHz is not below 10 MHz")
    for name, f in [("tile reference", lmx["A_mhz"]), ("sample clock / 16", tile_msps / 16),
                    ("fabric clock", fabric_mhz), ("PL clock", lmk["outputs"].get(8))]:
        if f and not whole(f, lmk["sysref_mhz"]):
            bad.append(f"SYSREF {lmk['sysref_mhz']:g} MHz does not divide the {name}, {f:g} MHz")
    return bad


def use_external(words: list[int]) -> list[int]:
    """The same LMK file, but locked to CLKin0 (SMA J11) instead of the TCXO.

    CLKin_SEL_MODE is bits 6 to 4 of register 0x147: 1 is CLKin1, 0 is CLKin0.
    """
    hits = [i for i, w in enumerate(words) if w >> 8 == 0x147]
    if not hits:
        raise ValueError("no write to register 0x147 in this file: it is not an LMK04828 file")
    out = list(words)
    out[hits[-1]] = out[hits[-1]] & ~0x70
    return out


def offset_hz(rf_mhz: float, ppm: float) -> float:
    return rf_mhz * ppm                                  # MHz times parts per million is Hz


def report(lmk: dict, lmx: dict, problems: list[str]) -> str:
    src = (f"CLKin{lmk['input']}, {CLKIN[lmk['input']]} (manual)" if lmk["input"] is not None else
           f"{lmk['input_mode']}, from CLKin" + " or CLKin".join(str(i) for i in lmk["auto_inputs"]))
    i = lmk["input"] if lmk["input"] is not None else lmk["auto_inputs"][0]
    lines = [f"reference    {src}",
             f"PLL1         {1000 * lmk['pll1_pd_mhz'][i]:g} kHz at the phase detector, locks the {VCXO_MHZ:g} MHz VCXO"
             + (", zero-delay" if lmk["zero_delay"] else ""),
             f"PLL2         {lmk['pll2_pd_mhz']:g} MHz at the phase detector, VCO {lmk['vco_mhz']:g} MHz"]
    lines += [f"  {f:8.3f} MHz  {LMK_OUT.get(x, f'output {x}')}" for x, f in sorted(lmk["outputs"].items())]
    lines.append(f"  {lmk['sysref_mhz']:8.3f} MHz  SYSREF")
    if lmk["output_ref_mhz"]:
        lines.append(f"  {lmk['output_ref_mhz']:8.3f} MHz  OUTPUT_REF, SMA J10")
    lines.append(f"LMX2594      {lmx['pd_mhz']:g} MHz at the phase detector, VCO {lmx['vco_mhz']:g} MHz"
                 + ("" if lmx["integer"] else ", fractional"))
    for p in "AB":
        f = lmx[f"{p}_mhz"]
        lines.append(f"  {f'{f:8.3f} MHz' if f else '     off    '}  RFCLK_{p} connectors")
    lines += [f"problem: {b}" for b in problems] or ["plan OK"]
    return "\n".join(lines)


# ---------------------------------------------------------------- on the board

def board(external: bool) -> int:
    """Load the base overlay, program the CLK104, and read back what the tiles say."""
    import time

    import xrfclk.xrfclk as clk
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    if not clk.lmk_devices:
        clk._find_devices()
    clk._read_tics_output()
    if external:
        clk._Config["lmk04828"][245.76] = use_external(clk._Config["lmk04828"][245.76])
    clk.set_ref_clks(lmk_freq=245.76, lmx_freq=491.52)
    time.sleep(1.0)                                      # PLL1's loop is tens of hertz wide: give it time
    dl = decode_lmk(lmk_registers(clk._Config["lmk04828"][245.76]))
    dx = decode_lmx(lmx_registers(clk._Config["lmx2594"][491.52]), 245.76)
    print(report(dl, dx, check(dl, dx)))
    good = True
    status = base.radio.rfdc.IPStatus
    for kind, first in (("ADC", 224), ("DAC", 228)):
        for i, t in enumerate(status[f"{kind}TileStatus"]):
            good &= not t["IsEnabled"] or (t["TileState"] == 15 and t["PLLState"] == 1)
            print(f"{kind} tile {first + i}  enabled {t['IsEnabled']}  state {t['TileState']:2d}  PLL {t['PLLState']}")
    print("now look at the CLK104: DS1 is the LMK04828, DS2 the ADC LMX2594, DS3 the DAC LMX2594")
    return 0 if good else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lmk", help="LMK04828 register file")
    ap.add_argument("--lmx", help="LMX2594 register file")
    ap.add_argument("--tile", type=float, default=4915.2, help="sample rate to check against, MSPS (default 4915.2)")
    ap.add_argument("--fabric", type=float, default=307.2, help="fabric clock to check against, MHz (default 307.2)")
    ap.add_argument("--external", action="store_true", help="switch the reference to SMA J11")
    ap.add_argument("--board", action="store_true", help="program the CLK104 (needs PYNQ on the ZCU208 or ZCU216, as root)")
    ap.add_argument("--ppm", type=float, help="reference error in parts per million")
    ap.add_argument("--rf", type=float, default=1000.0, help="tone frequency in MHz for --ppm (default 1000)")
    a = ap.parse_args(argv)
    if a.board:
        return board(a.external)
    if a.ppm is not None:
        hz = offset_hz(a.rf, a.ppm)
        n = 32768
        print(f"{a.ppm:g} ppm at {a.rf:g} MHz is {hz:g} Hz: {abs(hz) / (2457.6e6 / n):.3f} of a {n}-sample bin, "
              f"and {360 * abs(hz) * n / 2457.6e6:.1f} degrees of phase across the capture")
        return 0
    lmk = lmk_registers(read_tics(a.lmk)) if a.lmk else dict(PYNQ_LMK)
    lmx = lmx_registers(read_tics(a.lmx)) if a.lmx else dict(PYNQ_LMX)
    if a.external:
        lmk[0x147] = use_external([0x14700 | lmk[0x147]])[0] & 0xFF
    dl = decode_lmk(lmk)
    dx = decode_lmx(lmx, dl["outputs"].get(0, math.nan))
    problems = check(dl, dx, a.tile, a.fabric)
    print(report(dl, dx, problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
