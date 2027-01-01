#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From data-sheet numbers to SNR, SINAD and ENOB, as in F5 module 3.

Four functions are yours to write. Run `make test` until they pass.

    python3 specs.py             predict SNR, SINAD and ENOB for a Gen 3 RF-ADC from DS926
    python3 specs.py --measure   the same, next to a measurement of a model RF-ADC

Needs NumPy for --measure only.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))    # labs/, for ds926.py and rfs.py
import ds926  # noqa: E402


def noise_dbfs(nsd: float, bandwidth_hz: float) -> float:
    """Total noise, in dBFS, when `nsd` dBFS/Hz fills `bandwidth_hz`."""
    # A density times a bandwidth is a power. In dB, a product is a sum.
    raise NotImplementedError("noise_dbfs")


def snr_db(level_dbfs: float, nsd: float, bandwidth_hz: float) -> float:
    """SNR of a tone at `level_dbfs` over that bandwidth."""
    # Use noise_dbfs.
    raise NotImplementedError("snr_db")


def sinad_db(snr: float, *harmonics_dbc: float) -> float:
    """SINAD from an SNR in dB and harmonics in dBc. Powers add, decibels do not."""
    # Turn each dB value into a power ratio to the tone, add them, and turn the sum back.
    raise NotImplementedError("sinad_db")


def enob(sinad: float) -> float:
    """The number of ideal bits whose quantization noise alone would give this SINAD, for a full-scale tone."""
    # Turn 6.02 N + 1.76 around.
    raise NotImplementedError("enob")


def predict(f_mhz: float, nsd_table: dict, level_dbfs: float = -1.0) -> tuple[float, float, float]:
    """(SNR, SINAD, ENOB) of a DS926 tone over the data sheet's own first Nyquist zone."""
    snr = snr_db(level_dbfs, nsd_table[f_mhz], ds926.FS_MSPS * 1e6 / 2)
    sinad = sinad_db(snr, ds926.HD2[f_mhz], ds926.HD3[f_mhz])
    return snr, sinad, enob(sinad)


def measure_model(f_mhz: float, jitter_fs: float = 51.0, n: int = 1 << 17):
    """Sample a tone with a model RF-ADC that has DS926's noise and harmonics, and measure it."""
    import rfs
    fs = ds926.FS_MSPS
    f = rfs.on_bin(f_mhz, fs, n)
    # The data sheet's harmonics are for -1 dBFS; the model wants them at full scale.
    adc = rfs.Adc(fs=fs, bits=14, nsd=ds926.NSD_IDLE, jitter_fs=jitter_fs,
                  hd2=ds926.HD2[f_mhz] + 1, hd3=ds926.HD3[f_mhz] + 2)
    return rfs.measure(adc.sample([(f, -1.0)], n), f, fs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--measure", action="store_true", help="also measure a model RF-ADC")
    args = ap.parse_args(argv)
    print("Gen 3 dual RF-ADC tile, 5.0 GSPS, tone at -1 dBFS, external sample clock")
    print("   f in      NSD       SNR   SINAD    ENOB" + ("   |  model: SNR   SINAD    ENOB" if args.measure else ""))
    for f in ds926.NSD_EXTERNAL_CLOCK:
        snr, sinad, bits = predict(f, ds926.NSD_EXTERNAL_CLOCK)
        row = f"{f:5d} MHz  {ds926.NSD_EXTERNAL_CLOCK[f]:6.1f}  {snr:6.1f}  {sinad:6.1f}  {bits:6.2f}"
        if args.measure:
            r = measure_model(f)
            row += f"   |         {r.snr:5.1f}  {r.sinad:6.1f}  {r.enob:6.2f}"
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
