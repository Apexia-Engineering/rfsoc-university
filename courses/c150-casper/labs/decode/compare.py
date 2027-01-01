#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One signal, two instruments: the spectrum from the BRAMs, and one that Python makes from a snapshot.

    python3 compare.py                                  the simulated board
    python3 compare.py --board 192.168.2.140 --adc 3    a real one that runs CASPER's published design

Python uses the same filter bank in floating point. Both levels are in dBFS: a complex sine that fills
the 16-bit samples is 0. If the two agree, your decoding, your scaling and the FPGA's arithmetic agree.

On a board, with the input terminated, this also tests the prediction of module 7: that the published
accumulator cuts off most of the converter's noise. If it does, the floor in the first row is several dB
below the one in the second. Load the design and bring the converters to state 15 first. This form has
not been run on a board yet.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "solution"), str(HERE.parent / "casper-dsp")]
import decode  # noqa: E402
from casper_dsp import pfb_coeffs  # noqa: E402
from mistakes import running_board, snapshots  # noqa: E402

N, TAPS, GAIN = 2048, 4, 1.0039                      # GAIN: what the filter does to a tone in a channel's centre
ACC_LEN = 1 << 18


def from_memories(fpga) -> np.ndarray:
    """The accumulator has 34 fraction bits, and the filter bank halves the amplitude."""
    _, total = decode.spectrum(fpga)
    return total / fpga.read_uint("acc_len") * 2.0**-34 / (GAIN / 2) ** 2


def from_samples(x: np.ndarray) -> tuple[np.ndarray, int]:
    frames, c = x.reshape(-1, N), pfb_coeffs(11, TAPS).reshape(TAPS, N)
    count = len(frames) - TAPS + 1
    folded = sum(c[t] * frames[t:t + count] for t in range(TAPS))
    return (np.abs(np.fft.fft(folded, axis=1) / N / GAIN) ** 2).mean(axis=0), count


def describe(power: np.ndarray) -> tuple[int, float, float, float]:
    """Strongest channel, its level, mean and scatter of the floor. Skips the tone, its neighbours and
    every other line, which is anything at twice the median."""
    with np.errstate(divide="ignore"):
        k, level = int(power.argmax()), 10 * np.log10(power)
    quiet = (np.abs(np.arange(N) - k) > 8) & (power < 2 * np.median(power)) & (power > 0)
    if not quiet.any():
        return k, float(level[k]), float("-inf"), float("nan")
    return k, float(level[k]), float(10 * np.log10(power[quiet].mean())), float(level[quiet].std())


def real_board(host: str, adc: int):
    """Set up CASPER's complex spectrometer on a board, and wait for a clean accumulation."""
    import casperfpga
    fpga = casperfpga.CasperFpga(host)
    fpga.get_system_information()
    fpga.write_int("acc_len", ACC_LEN)
    fpga.write_int("adc_chan_sel", adc)
    fpga.write_int("cnt_rst", 1), fpga.write_int("cnt_rst", 0)
    end = time.monotonic() + 10

    def until(name: str, value: int) -> None:
        while fpga.read_uint(name) < value:
            if time.monotonic() > end:
                raise SystemExit(f"{name} stays below {value}: is there a clock?")
            time.sleep(0.05)
    until("sync_cnt", 1)
    until("acc_cnt", fpga.read_uint("acc_cnt") + 2)         # the sum that ran at the sync is too long
    return fpga


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--board", metavar="HOST", help="a real board")
    ap.add_argument("--adc", type=int, default=3, help="0 ADC_D, 1 ADC_C, 2 ADC_B, 3 ADC_A (default)")
    a = ap.parse_args()
    board, fpga = (None, real_board(a.board, a.adc)) if a.board else running_board()
    python, count = from_samples(decode.iq(*snapshots(board, fpga, together=True)))
    print("                     channel     tone     floor   scatter   spectra")
    for name, power, spectra in (("q1 to q8", from_memories(fpga), fpga.read_uint("acc_len")), ("Python, 1 snapshot", python, count)):
        k, tone, floor, scatter = describe(power)
        print(f"{name:20s} {k:6d}  {tone:8.2f}  {floor:8.2f}  {scatter:7.3f}   {spectra:7d}")
