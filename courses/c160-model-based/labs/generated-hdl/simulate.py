#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the generated 4096-point FFT on real numbers and compare it with NumPy.

GHDL turns the 49 VHDL files into one Verilog netlist, and Verilator compiles that into a
program. GHDL can also run the VHDL directly, hundreds of times more slowly. Times are processor
time.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

import inventory as inv

LAB = Path(__file__).resolve().parent
BUILD = LAB / "build"
TOP = "SpectrumAnalyser_src_FFT_HDL_Optimized_4096"
N = 4096


def sh(*cmd, cwd=BUILD, **kw):
    return subprocess.run([str(c) for c in cmd], cwd=cwd, check=True, text=True, **kw)


def build() -> Path:
    exe = BUILD / "obj" / f"V{TOP}"
    if exe.exists():
        return exe
    BUILD.mkdir(exist_ok=True)
    files = inv.read(inv.DESIGN)
    sources = [inv.DESIGN / "SpectrumAnalyser_src_Spectrum_Analyser_pkg.vhd",
               *(inv.DESIGN / f"{name}.vhd" for name in inv.closure(files, TOP))]
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    sh("ghdl", "-i", "--std=08", *sources)
    sh("ghdl", "-m", "--std=08", TOP, **quiet)
    with open(BUILD / "fft.v", "w", encoding="utf-8") as out:
        sh("ghdl", "--synth", "--std=08", "--out=verilog", TOP, stdout=out, stderr=subprocess.DEVNULL)
    sh("verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "--top-module", TOP,
       "fft.v", LAB / "bench.cpp", "-Mdir", "obj", **quiet)
    return exe


def fft(i: np.ndarray, q: np.ndarray, flush_frames: int = 2) -> tuple[np.ndarray, dict]:
    """Whole frames of 16-bit I and Q -> the generated FFT's outputs, as it orders and scales them.
    Frames of zeros follow. With flush_frames=0 validIn stays low after the last sample instead."""
    exe = build()
    flush = np.zeros(flush_frames * N, dtype=np.int64)
    np.savetxt(BUILD / "in.txt", np.column_stack([np.r_[i, flush], np.r_[q, flush]]), fmt="%d")
    clocks, first, seconds = sh(exe, len(i), capture_output=True).stdout.split()
    out = np.loadtxt(BUILD / "out.txt", dtype=np.int64)
    return out[:, 0] + 1j * out[:, 1], dict(clocks=int(clocks), latency=int(first), seconds=float(seconds))


def main() -> int:
    if not inv.DESIGN.exists():
        print("run `make fetch` first")
        return 1
    rng = np.random.default_rng(1)
    n = np.arange(2 * N)
    x = 0.5 * np.exp(2j * np.pi * 949.3 * n / N) + 1e-3 * (rng.normal(size=2 * N) + 1j * rng.normal(size=2 * N))
    i, q = (np.round(v * 2**15).astype(np.int64) for v in (x.real, x.imag))
    y, info = fft(i, q)
    for f in range(2):
        want = np.fft.fft(i[f * N:(f + 1) * N] + 1j * q[f * N:(f + 1) * N])
        got = y[f * N:(f + 1) * N]
        print(f"frame {f}: peak bin {np.argmax(np.abs(got))}, magnitude {np.abs(got).max() / 2**15:.2f}; "
              f"NumPy {np.abs(want).max() / 2**15:.2f}; largest error {np.abs(got - want).max() / 2**15:.4f}")
    rate = info["clocks"] / info["seconds"]
    print(f"first output {info['latency']} clocks after the first input")
    print(f"{info['clocks']} clocks in {info['seconds']:.2f} s: {rate / 1e3:.0f} thousand a second, "
          f"1/{307.2e6 / rate:,.0f} of a 307.2 MHz fabric")
    alone, info = fft(i[:N], q[:N], flush_frames=0)
    print(f"one frame and then no more input: all {len(alone)} results come out, the last after {info['clocks']} clocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
