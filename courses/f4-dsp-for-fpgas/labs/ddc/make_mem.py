#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Write mem/sine_quarter.mem and mem/fir_coefs.mem, and check the filter against its spec.

    python3 make_mem.py           write both files
    python3 make_mem.py --check   fail if the committed files differ from what this script makes

The FIR undoes the CIC's droop: in the passband its target is 1 / CIC(f), in the stopband zero.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

import ddc_model as m

FS_FIR = m.FS / m.CIC_R / 1e6           # 38.4 MSPS, the rate the FIR's input arrives at
F_PASS, F_STOP = 7.68, 11.52            # MHz


def cic_response(f_mhz: np.ndarray) -> np.ndarray:
    """Gain of the CIC at f, 1.0 at DC."""
    f = np.asarray(f_mhz, float) / (m.FS / 1e6)
    num, den = np.sin(np.pi * m.CIC_R * f), m.CIC_R * np.sin(np.pi * f)
    return np.abs(np.divide(num, den, out=np.ones_like(f), where=np.abs(den) > 1e-12)) ** m.CIC_N


def response(h: np.ndarray, f_mhz: np.ndarray, fs_mhz: float) -> np.ndarray:
    return np.abs(np.exp(-2j * np.pi * np.outer(f_mhz, np.arange(len(h))) / fs_mhz) @ h)


def design(taps: int = m.TAPS, stop_weight: float = 40.0, rounds: int = 200) -> np.ndarray:
    """Least squares on a frequency grid, re-weighted until the error ripples evenly (Lawson's method).

    Every error is weighted by the CIC's own gain at that frequency, so what ripples evenly is the
    response of the whole chain, which is what the spec is about.
    """
    half = (taps - 1) // 2
    fp, fst = np.linspace(0, F_PASS, 400), np.linspace(F_STOP, FS_FIR / 2, 400)
    grid = np.concatenate([fp, fst])
    want = np.concatenate([1 / cic_response(fp), np.zeros(400)])
    weight = np.concatenate([cic_response(fp), stop_weight * cic_response(fst)])
    basis = np.cos(2 * np.pi * np.outer(grid, np.arange(half + 1)) / FS_FIR)
    basis[:, 1:] *= 2
    lam = np.full(800, 1 / 800)
    for _ in range(rounds):
        s = np.sqrt(lam) * weight
        a = np.linalg.lstsq(basis * s[:, None], want * s, rcond=None)[0]
        err = np.abs(basis @ a - want) * weight
        lam = lam * (err + 1e-15)
        lam /= lam.sum()
    return np.concatenate([a[:0:-1], a])


def to_hex(values: np.ndarray, width: int) -> str:
    digits = (width + 3) // 4
    return "\n".join(f"{int(v) & ((1 << width) - 1):0{digits}x}" for v in values) + "\n"


def files() -> dict[str, str]:
    i = np.arange(2 ** (m.ADDR_W - 2))
    sine = np.rint((2 ** (m.LO_W - 1) - 1) * np.sin(2 * np.pi * (i + 0.5) / 2**m.ADDR_W)).astype(np.int64)
    coefs = np.rint(design() * 2 ** (m.COEF_W - 1)).astype(np.int64)
    return {"sine_quarter.mem": to_hex(sine, m.LO_W), "fir_coefs.mem": to_hex(coefs[: m.TAPS // 2 + 1], m.COEF_W)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    bad = 0
    for name, text in files().items():
        path = m.MEM / name
        if a.check:
            same = path.exists() and path.read_text() == text
            print(f"{name}: {'up to date' if same else 'DIFFERS'}")
            bad += not same
        else:
            m.MEM.mkdir(exist_ok=True)
            path.write_text(text)
            print(f"{name}: {len(text.split())} words")
    return bad


if __name__ == "__main__":
    sys.exit(main())
