# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The two instruments behind spectrumd: the core on a board, and the golden model on a laptop.

Both have the same five members, and the rest of the server cannot tell them apart:

    simulated, fs_hz, nco_hz
    identity() -> int                   the ID register
    run(avg_log2) -> (bytes, int)       one run: the power window as it is in memory, and STATUS
    retune(nco_hz)                      may raise Refused
    reset()                             clears the two sticky STATUS bits
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path

DONE, GAP = 1 << 1, 1 << 3


class Refused(ValueError):
    """A setting that this instrument cannot take. The client gets the text."""


class Board:
    """The core, through the C driver of module 9 (labs/uio), built as a shared library."""
    simulated = False

    class _Spec(ctypes.Structure):
        _fields_ = [("reg", ctypes.POINTER(ctypes.c_uint32)), ("size", ctypes.c_size_t), ("reg_fd", ctypes.c_int),
                    ("irq_fd", ctypes.c_int), ("count", ctypes.c_uint32)]

    def __init__(self, library: str, name: str = "spectrum", nco_hz: float = 1228.8e6, fs_hz: float = 307.2e6):
        self.lib = ctypes.CDLL(library)
        self.spec, self.nco_hz, self.fs_hz = self._Spec(), nco_hz, fs_hz
        self._check(self.lib.spec_open(ctypes.byref(self.spec), name.encode(), b"/sys/class/uio", b"/dev"))
        self.power = (ctypes.c_uint64 * 4096)()

    @staticmethod
    def _check(r: int) -> int:
        if r < 0:
            raise OSError(-r, os.strerror(-r))
        return r

    def identity(self) -> int:
        return self.spec.reg[0]

    def run(self, avg_log2: int) -> tuple[bytes, int]:
        # A run takes 2^k frames of 13.33 us. Allow twice that, and a second.
        limit = 1000 + int(2 * (1 << avg_log2) * 4096 / self.fs_hz * 1000)
        status = self._check(self.lib.spec_run(ctypes.byref(self.spec), avg_log2, limit, self.power))
        return bytes(self.power), status

    def retune(self, nco_hz: float) -> None:
        raise Refused("the NCO is set when the board starts (module 7). Restart with another --nco-mhz")

    def reset(self) -> None:
        self.spec.reg[1] = 2                    # CTRL, soft reset

    def connect(self, tones) -> None:
        raise Refused("this is a real input: connect a real cable")


class Simulated:
    """The golden model on made-up samples. Every run up to 256 frames gets new noise. Longer runs
    average 256 frames too, and repeat: a laptop cannot do in Python what the core does in logic."""
    simulated = True

    def __init__(self, nco_hz: float = 1228.8e6):
        sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "capstone" / "model"))
        import regs
        import spectrum_model
        self.model, self.regs = spectrum_model, regs
        self.fs_hz, self.nco_hz = spectrum_model.FS * 1e6, nco_hz
        self.tones: list[tuple[float, float]] = [(1300.0, 0.25)]
        self.sticky, self.seed, self.long = 0, 0, {}

    def identity(self) -> int:
        return self.regs.ID_VALUE

    def run(self, avg_log2: int) -> tuple[bytes, int]:
        k, key = min(avg_log2, 8), (tuple(self.tones), self.nco_hz)
        if avg_log2 > 8 and key in self.long:
            time.sleep(0.002)
            return self.long[key], DONE | self.sticky
        self.seed += 1
        i, q = self.model.simulate(self.tones, self.model.NFFT << k, nco=self.nco_hz / 1e6, seed=self.seed)
        power = self.model.measure(i, q, k).astype("<u8").tobytes()
        if avg_log2 > 8:
            self.long = {key: power}
        return power, DONE | self.sticky

    def retune(self, nco_hz: float) -> None:
        if not 0 <= nco_hz <= 2457.6e6:
            raise Refused("nco_mhz is 0 to 2457.6, the first Nyquist zone")
        self.nco_hz = nco_hz

    def reset(self) -> None:
        self.sticky = 0

    def connect(self, tones) -> None:
        """Plays the cable: a list of [MHz, amplitude]. An empty list is a terminated input."""
        tones = [(float(f), float(a)) for f, a in tones]
        if len(tones) > 8 or any(not 0 <= a <= 1 for _, a in tones):
            raise Refused("up to 8 tones of amplitude 0 to 1")
        self.tones = tones
