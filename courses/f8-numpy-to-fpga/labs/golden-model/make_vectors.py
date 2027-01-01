# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Freeze the golden model: write the test vectors that every later lab must match.

    python3 make_vectors.py           write vectors/ and export/
    python3 make_vectors.py --check   regenerate in memory and compare with the files

Each part of the input is there to make one kind of bug visible. The manifest
counts how often each corner was really reached, so "the test covers it" is a
number you can read and not a hope.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "solution")]

import formats as f  # noqa: E402
from golden import accumulate, fir_golden  # noqa: E402

SEED = 8
HI, LO = 2**15 - 1, -(2**15)


def tie_block(h: np.ndarray, rng: np.random.Generator, count: int) -> np.ndarray:
    """Blocks of 31 samples whose last output lands exactly halfway between two integers.

    Random data almost never does that (1 output in 131072), so the ties are built:
    fill 30 samples at random, then solve for the one that completes the tie.
    """
    half, full = 1 << (f.SHIFT - 1), 1 << f.SHIFT
    blocks = []
    while len(blocks) < count:
        x = rng.integers(-20000, 20000, size=len(h))
        rest = int(np.dot(h[1:], x[-2::-1]))             # every tap but h[0]
        for last in range(-20000, 20000):
            if (rest + int(h[0]) * last) % full == half:
                x[-1] = last
                blocks.append(x)
                break
    return np.concatenate(blocks)


def stimulus(h: np.ndarray) -> list[tuple[str, np.ndarray, str]]:
    """(name, samples, the bug it is there to expose)"""
    rng = np.random.default_rng(SEED)
    n = np.arange(400)
    worst = np.where(h[::-1] >= 0, HI, LO)               # every product as positive as it gets
    tone = 0.25 * np.sin(2 * np.pi * 0.03 * n) + 0.25 * np.sin(2 * np.pi * 0.3 * n)
    gap = np.zeros(len(h), dtype=np.int64)
    return [
        ("impulse", np.r_[HI, np.zeros(40, int), LO, np.zeros(40, int)], "wrong, missing or swapped taps"),
        ("step", np.r_[np.full(40, HI), np.full(40, LO), gap], "wrong gain, sign errors at the most negative input"),
        ("worst", np.r_[worst, gap, -worst - 1, gap], "an accumulator that is too narrow, no saturation"),
        ("tone", np.r_[f.to_fixed(tone, f.X_BITS, f.X_FRAC), gap], "nothing much: this is the quiet case that always passes"),
        ("ties", np.r_[tie_block(h, rng, 24), gap], "rounding that treats halves differently"),
        ("noise", np.r_[rng.integers(LO, HI + 1, size=400), gap], "everything else, at full scale"),
    ]


def build() -> tuple[dict[str, str], dict]:
    h = f.taps()
    parts = stimulus(h)
    x = np.concatenate([p[1] for p in parts]).astype(np.int64)
    acc = accumulate(x, h)
    y = fir_golden(x, h, f.SHIFT, f.Y_BITS)
    rounded = (acc + (1 << (f.SHIFT - 1))) >> f.SHIFT
    ties = (acc % (1 << f.SHIFT)) == (1 << (f.SHIFT - 1))

    def hexfile(v: np.ndarray, bits: int) -> str:
        return "".join(f"{int(a) & ((1 << bits) - 1):0{bits // 4}x}\n" for a in v)

    files = {"x.hex": hexfile(x, f.X_BITS), "h.hex": hexfile(h, f.H_BITS), "y.hex": hexfile(y, f.Y_BITS)}
    start = np.cumsum([0] + [len(p[1]) for p in parts])
    manifest = {
        "model": "fir_golden, 31 taps, version 1",
        "formats": {
            "x": [f.X_BITS, f.X_FRAC], "h": [f.H_BITS, f.H_FRAC], "y": [f.Y_BITS, f.Y_FRAC],
            "acc_bits": f.ACC_BITS, "shift": f.SHIFT, "rounding": "add half, shift right", "overflow": "saturate",
        },
        "seed": SEED,
        "samples": int(len(x)),
        "parts": [{"name": p[0], "start": int(s), "samples": len(p[1]), "exposes": p[2]} for p, s in zip(parts, start)],
        "reached": {
            "acc_min": int(acc.min()), "acc_max": int(acc.max()),
            "saturated_high": int((rounded > y).sum()), "saturated_low": int((rounded < y).sum()),
            "ties_positive": int((ties & (acc > 0)).sum()), "ties_negative": int((ties & (acc < 0)).sum()),
            "negative_outputs": int((y < 0).sum()), "nonzero_outputs": int((y != 0).sum()),
        },
        "sha256": {name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()},
    }
    files["manifest.json"] = json.dumps(manifest, indent=2) + "\n"
    return files, manifest


def exports() -> dict[str, str]:
    """The taps as a SystemVerilog and a VHDL package, so nobody retypes 31 numbers."""
    h = f.taps()
    spdx = "{0} SPDX-FileCopyrightText: 2026 Apexia LLC\n{0} SPDX-License-Identifier: MIT\n"
    sv = spdx.format("//") + "// Written by make_vectors.py from formats.py. Change the taps there, not here.\n"
    sv += "package fir_coefs_pkg;\n"
    sv += f"  localparam int N_TAPS = {len(h)};\n  localparam int H_BITS = {f.H_BITS};\n  localparam int SHIFT  = {f.SHIFT};\n"
    sv += f"  localparam int ACC_BITS = {f.ACC_BITS};\n\n"
    sv += "  function automatic logic signed [H_BITS-1:0] coef(input int k);\n    case (k)\n"
    for k, v in enumerate(h):
        sv += f"      {k:2d}: coef = {'-' if v < 0 else ' '}16'sd{abs(int(v))};\n"
    sv += "      default: coef = 16'sd0;\n    endcase\n  endfunction\nendpackage\n"
    vh = spdx.format("--") + "-- Written by make_vectors.py from formats.py. Change the taps there, not here.\n\n"
    vh += "package fir_coefs_pkg is\n\n"
    vh += f"  constant N_TAPS   : integer := {len(h)};\n  constant H_BITS   : integer := {f.H_BITS};\n  constant SHIFT    : integer := {f.SHIFT};\n"
    vh += f"  constant ACC_BITS : integer := {f.ACC_BITS};\n\n"
    vh += "  type coef_array_t is array(0 to N_TAPS - 1) of integer range -32768 to 32767;\n\n  constant COEF : coef_array_t :=\n  (\n"
    vh += ",\n".join(f"    {k:<2} => {int(v)}" for k, v in enumerate(h))
    vh += "\n  );\n\nend package fir_coefs_pkg;\n"
    return {"fir_coefs_pkg.sv": sv, "fir_coefs_pkg.vhd": vh}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the committed files, write nothing")
    args = ap.parse_args()
    files, manifest = build()
    want = {HERE / "vectors" / k: v for k, v in files.items()} | {HERE / "export" / k: v for k, v in exports().items()}
    if args.check:
        stale = [p.relative_to(HERE) for p, text in want.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
        if stale:
            print("frozen vectors do not match the model:", ", ".join(map(str, stale)))
            return 1
        print(f"frozen: {manifest['samples']} samples, x.hex sha256 {manifest['sha256']['x.hex'][:12]}, y.hex sha256 {manifest['sha256']['y.hex'][:12]}")
        return 0
    for path, text in want.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"wrote {manifest['samples']} samples")
    for name, count in manifest["reached"].items():
        print(f"  {name:17} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
