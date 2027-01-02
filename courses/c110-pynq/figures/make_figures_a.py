#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Rebuild the figures of 110 modules 1 to 6: python3 figures/make_figures_a.py

Each function returns the JSON one <Plot> draws. The rates are arithmetic from labs/dma/rates.py.
The buffers come from the fake hardware in labs/fakehw. Noise is seeded, so the files do not change
from run to run. Needs NumPy.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / "fakehw"), str(LABS / "dma")]
import fakehw as fh  # noqa: E402
import rates  # noqa: E402

FS = 2457.6e6  # complex samples a second from a base overlay channel


def r(x, nd=3):
    return [round(float(v), nd) for v in np.asarray(x)]


def mmio_rate():
    """MB/s that 32-bit register accesses can move, against the time one access takes."""
    t = np.geomspace(0.05, 100, 120)  # microseconds
    return {
        "settings": "32-BIT ACCESSES · ONE AT A TIME · COMPUTED",
        "x": {"label": "Time per access (µs)", "min": 0.05, "max": 100, "log": True},
        "y": {"label": "MB/s", "min": 0.01, "max": 20000, "log": True},
        "series": [{"name": "register reads in a loop", "x": r(t, 4), "y": r(4 / t, 4)}],
        "lines": [
            {"y": rates.stream_mbs(2457.6), "label": "one channel, 2457.6 MSPS I/Q"},
            {"y": rates.stream_mbs(307.2), "label": "307.2 MSPS I/Q"},
            {"y": 0.192, "label": "48 kHz stereo audio, 16-bit"},
        ],
        "bands": [{"x0": 1, "x1": 40, "label": "a Python loop"}],
    }


def transfer_size():
    """The rate a program sees, for three fixed costs per transfer."""
    size = np.geomspace(256, 64e6, 140)
    top = rates.port_mbs(mhz=310)
    return {
        "settings": "128 BITS AT 310 MHZ · 4960 MB/S PORT · COMPUTED",
        "x": {"label": "Bytes in one transfer", "min": 256, "max": 64e6, "log": True},
        "y": {"label": "MB/s the program sees", "min": 1, "max": 10000, "log": True},
        "series": [
            {"name": f"{t} µs per transfer", "x": r(size, 0), "y": r(rates.effective_mbs(size, top, t), 2)}
            for t in (50, 200, 1000)
        ],
        "lines": [{"y": top, "label": "the port"}],
        "marks": [{"x": rates.half_rate_bytes(top, 200), "y": top / 2, "label": "half the port, 992 kB"}],
    }


def tone(n, mhz, phase=0.0, amp=12000):
    t = np.arange(n) / FS
    z = amp * np.exp(2j * np.pi * (mhz * 1e6 * t + phase))
    out = np.empty(2 * n, dtype=np.int16)
    out[0::2], out[1::2] = np.round(z.real), np.round(z.imag)
    return out


def stale_buffer():
    """A cached buffer after the DMA is done and before anybody calls invalidate().

    The processor still holds the last capture. Its cache has dropped some lines by chance, and
    those now show the new capture. One 64-byte line is 16 complex samples.
    """
    n = 192
    m = fh.Machine()
    buf = m.dram.allocate(2 * n, "i2", cacheable=1)
    buf[:] = tone(n, 38.4, 0.0)
    m.dram.write(buf.physical_address, tone(n, 38.4, 0.33).tobytes())
    buf.evict([1, 4, 5, 8, 11])
    return {
        "settings": "38.4 MHZ TONE · 2457.6 MSPS · 192 SAMPLES · SIMULATED",
        "x": {"label": "Sample", "min": 0, "max": n},
        "y": {"label": "I (16-bit code)", "min": -14000, "max": 14000},
        "series": [{"name": "what Python reads", "x0": 0, "dx": 1, "y": r(buf[0::2], 0)}],
    }


def lost_beat():
    """The phase of a 1000 MHz tone in one long capture, less the phase it should have."""
    n, lost_at, lost = 32768, 20000, 8
    rng = np.random.default_rng(7)
    f = (1000 - 1228.8) * 1e6
    k = np.arange(n + lost)
    z = np.exp(2j * np.pi * f * k / FS) + (rng.normal(size=n + lost) + 1j * rng.normal(size=n + lost)) * 0.01
    z = np.delete(z, slice(lost_at, lost_at + lost))
    phase = np.angle(z * np.exp(-2j * np.pi * f * np.arange(n) / FS), deg=True)
    step = 32
    return {
        "settings": "1000 MHZ TONE · NCO 1228.8 MHZ · N 32768 · SIMULATED",
        "x": {"label": "Sample", "min": 0, "max": n},
        "y": {"label": "Phase error (degrees)", "min": -180, "max": 180},
        "series": [{"name": "every 32nd sample", "x0": 0, "dx": step, "y": r(phase[::step], 1), "style": "points"}],
    }


def main():
    for name, make in {
        "mmio-rate": mmio_rate,
        "transfer-size": transfer_size,
        "stale-buffer": stale_buffer,
        "lost-beat": lost_beat,
    }.items():
        (HERE / f"{name}.json").write_text(json.dumps(make(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(name)


if __name__ == "__main__":
    main()
