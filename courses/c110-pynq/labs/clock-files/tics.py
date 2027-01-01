#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a TICS Pro register file, say what clock it really makes, and make a new one from it.

    python3 tics.py LMX2594_491.52.txt                     decode and check
    python3 tics.py LMX2594_491.52.txt --osc 245.76        with the input frequency, MHz
    python3 tics.py LMX2594_491.52.txt --retune 409.6 --out LMX2594_409.6.txt

xrfclk picks a file by the number in its name and never looks at the contents, so this does.
Field positions are from TI's LMX2594 (SNAS696) and LMK04828 (SNAS605) data sheets.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CHDIV = [2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 72, 96, 128, 192, 256, 384, 512, 768]
LMX_VCO = (7500.0, 15000.0)             # MHz
LMX_VCO_DIVIDED = 11500.0               # the most the VCO may run at when dividing by 8 or more
LMX_COUNT = 113                         # R112 down to R0
DEFAULT_OSC = {"lmx2594": 245.76, "lmk04828": 160.0}     # the RFSoC 4x2's inputs


class FileError(ValueError):
    pass


def chip_and_label(path: str | Path) -> tuple[str, float]:
    """LMX2594_491.52.txt -> ("lmx2594", 491.52), the way xrfclk reads the name."""
    m = re.fullmatch(r"([A-Za-z0-9]+)_([0-9.]+)\.txt", Path(path).name)
    if not m:
        raise FileError(f"{Path(path).name}: xrfclk needs a name like CHIPNAME_frequency.txt")
    return m[1].lower(), float(m[2])


def read_words(text: str) -> list[int]:
    """The register words, strictly: every line must hold exactly one 0x number of six digits."""
    words = []
    for k, line in enumerate(text.splitlines(), 1):
        found = re.findall(r"0x([0-9A-Fa-f]+)\b", line)
        if len(found) != 1:
            raise FileError(f"line {k}: {line!r} has {len(found)} hex numbers, and xrfclk needs one on every line")
        if len(found[0]) != 6:
            raise FileError(f"line {k}: {line!r} is not a 24-bit word")
        if re.search(r"[a-f]", found[0]):
            raise FileError(f"line {k}: {line!r} has lower-case hex digits. xrfclk's pattern stops at the first one, "
                            f"so it would send 0x{as_xrfclk_reads(line):X}")
        words.append(int(found[0], 16))
    return words


def as_xrfclk_reads(line: str) -> int:
    """What xrfclk takes from a line: its pattern allows digits and upper-case A to F only."""
    return int(re.search(r"0x[0-9A-F]*", line)[0], 16)


def bits(value: int, high: int, low: int) -> int:
    return (value >> low) & ((1 << (high - low + 1)) - 1)


def set_bits(value: int, high: int, low: int, field: int) -> int:
    mask = ((1 << (high - low + 1)) - 1) << low
    return (value & ~mask) | (field << low & mask)


# ----------------------------------------------------------------- LMX2594
def decode_lmx(words: list[int], osc: float) -> dict:
    r = {w >> 16: w & 0xFFFF for w in words}
    n = bits(r[34], 2, 0) << 16 | r[36]
    num, den = r[42] << 16 | r[43], r[38] << 16 | r[39]
    pd = osc * (1 + bits(r[9], 12, 12)) * bits(r[10], 11, 7) / bits(r[12], 11, 0) / bits(r[11], 11, 4)
    vco = pd * (n + (num / den if num else 0))
    code = bits(r[75], 10, 6)
    div = CHDIV[code] if code < len(CHDIV) else None
    out = {}
    for name, mux, off in (("A", bits(r[45], 12, 11), bits(r[44], 6, 6)), ("B", bits(r[46], 1, 0), bits(r[44], 7, 7))):
        out[name] = None if off else {0: vco / div if div else None, 1: vco}.get(mux)
    return {"pd": pd, "n": n, "num": num, "vco": vco, "div": div, "out": out, "mash": bits(r[44], 2, 0),
            "fcal": bits(r[0], 3, 3), "reset": bits(r[0], 1, 1), "powerdown": bits(r[0], 0, 0)}


def check_lmx(words: list[int], osc: float, label: float) -> list[str]:
    bad = []
    order = [w >> 16 for w in words]
    if order != list(range(LMX_COUNT - 1, -1, -1)):
        bad.append(f"the file must hold R112 down to R0, {LMX_COUNT} words; xrfclk sends them in file order and "
                   "sends word 113 again at the end to start the VCO calibration")
        if set(order) != set(range(LMX_COUNT)):
            return bad
    d = decode_lmx(words, osc)
    if d["reset"] or d["powerdown"]:
        bad.append("R0 leaves the chip in reset or powered down")
    if not d["fcal"]:
        bad.append("R0 has FCAL_EN = 0, so the VCO is never calibrated and will not lock")
    if not LMX_VCO[0] <= d["vco"] <= LMX_VCO[1]:
        bad.append(f"the VCO would have to run at {d['vco']:.2f} MHz; its range is 7500 to 15000. Is the input really {osc} MHz?")
    if d["div"] and d["div"] >= 8 and d["vco"] > LMX_VCO_DIVIDED:
        bad.append(f"dividing by {d['div']} needs a VCO at or below 11500 MHz, not {d['vco']:.2f}")
    for name, f in d["out"].items():
        if f is not None and abs(f - label) > 1e-6 * label:
            bad.append(f"the name says {label} MHz, output {name} makes {f:.4f} MHz ({(f / label - 1) * 1e6:+.0f} ppm)")
    return bad


def retune_lmx(words: list[int], osc: float, want: float) -> list[int]:
    """The same file for another output frequency: same phase detector, integer N, new divider.

    Only N, CHDIV, PFD_DLY_SEL and the SEG1 driver bit change, so it works for integer multiples of
    the phase detector frequency over CHDIV. For anything else use TICS Pro."""
    d = decode_lmx(words, osc)
    if d["num"] or d["mash"]:
        raise FileError("this file uses the fractional divider; retune it in TICS Pro")
    for code, div in enumerate(CHDIV):
        vco = want * div
        n = vco / d["pd"]
        top = LMX_VCO_DIVIDED if div >= 8 else LMX_VCO[1]
        if LMX_VCO[0] <= vco <= top and abs(n - round(n)) < 1e-9 * n:
            n = round(n)
            edits = {34: (2, 0, n >> 16), 36: (15, 0, n & 0xFFFF), 75: (10, 6, code),
                     37: (13, 8, 1 if vco <= 12500 else 2), 31: (14, 14, int(div > 2))}
            return [w & 0xFF0000 | set_bits(w & 0xFFFF, *edits[w >> 16]) if w >> 16 in edits else w for w in words]
    raise FileError(f"no integer setting makes {want} MHz from a {d['pd']:.3f} MHz phase detector; use TICS Pro")


# ---------------------------------------------------------------- LMK04828
def decode_lmk(words: list[int], osc: float) -> dict:
    r = {w >> 8: w & 0xFF for w in words}
    n = bits(r[0x166], 1, 0) << 16 | r[0x167] << 8 | r[0x168]
    ref_div = bits(r[0x160], 3, 0) << 8 | r[0x161]
    prescale = bits(r[0x162], 7, 5) or 8
    prescale = 2 if prescale == 1 else prescale
    pd = osc * (1 + bits(r[0x162], 0, 0)) / ref_div
    vco = pd * prescale * n
    outs = {}
    for k in range(7):
        base = 0x100 + 8 * k
        if bits(r[base + 7], 2, 0) and not bits(r[base + 6], 3, 3):
            outs[2 * k] = vco / (bits(r[base], 4, 0) or 32)
    sysref = vco / (bits(r[0x13A], 4, 0) << 8 | r[0x13B])
    return {"pd": pd, "vco": vco, "outs": outs, "sysref": sysref}


def check_lmk(words: list[int], osc: float, label: float) -> list[str]:
    d = decode_lmk(words, osc)
    bad = []
    if not (2370 <= d["vco"] <= 2630 or 2920 <= d["vco"] <= 3080):
        bad.append(f"PLL2's VCO would have to run at {d['vco']:.2f} MHz; the LMK04828's ranges are 2370 to 2630 and 2920 to 3080")
    if not any(abs(f - label) < 1e-6 * label for f in d["outs"].values()):
        bad.append(f"the name says {label} MHz, and no output makes it")
    return bad


# -------------------------------------------------------------------- files
def write_lmx(words: list[int]) -> str:
    return "".join(f"R{w >> 16}\t0x{w:06X}\n" for w in words)


def describe(path: Path, osc: float | None) -> tuple[list[str], list[str]]:
    """(lines of description, problems)"""
    chip, label = chip_and_label(path)
    words = read_words(path.read_text(encoding="ascii"))
    osc = osc or DEFAULT_OSC.get(chip, 0)
    if chip == "lmx2594":
        bad = check_lmx(words, osc, label)
        if len({w >> 16 for w in words}) != LMX_COUNT:
            return [], bad
        d = decode_lmx(words, osc)
        outs = ", ".join(f"{k} {'off' if f is None else f'{f:.4f} MHz'}" for k, f in d["out"].items())
        return [f"{path.name}: {osc} MHz in -> phase detector {d['pd']:.3f} -> N {d['n']}"
                f"{' + fraction' if d['num'] else ''} -> VCO {d['vco']:.2f} -> /{d['div']} -> {outs}"], bad
    if chip == "lmk04828":
        d = decode_lmk(words, osc)
        outs = ", ".join(f"{k}: {f:.2f}" for k, f in d["outs"].items())
        return [f"{path.name}: {osc} MHz VCXO -> phase detector {d['pd']:.3f} -> VCO {d['vco']:.2f}",
                f"  clock outputs (MHz)  {outs};  SYSREF {d['sysref']:.3f}"], check_lmk(words, osc, label)
    return [f"{path.name}: {len(words)} words, chip {chip} not decoded"], []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--osc", type=float, help="the chip's input frequency, MHz (default: the RFSoC 4x2's)")
    ap.add_argument("--retune", type=float, metavar="MHZ", help="write a new LMX2594 file for this output")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    worst = 0
    for path in args.files:
        try:
            lines, bad = describe(path, args.osc)
            if args.retune:
                words = retune_lmx(read_words(path.read_text(encoding="ascii")), args.osc or 245.76, args.retune)
                out = args.out or Path(f"LMX2594_{args.retune}.txt")
                out.write_text(write_lmx(words), encoding="ascii")
                lines, bad = describe(out, args.osc)
        except (FileError, OSError, UnicodeDecodeError) as e:
            lines, bad = [], [f"{path.name}: {e}"]
        print("\n".join([*lines, *(f"  PROBLEM: {b}" for b in bad)]))
        worst |= bool(bad)
    return worst


if __name__ == "__main__":
    sys.exit(main())
