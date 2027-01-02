#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The HLS kernel in C simulation, dressed up as the register window of the finished block.

    python3 csim.py                     run the capstone's acceptance tests on the C++ kernel
    python3 csim.py --save build/capture    and keep the folder that acceptance.py reads

CsimIp answers reads and writes at the offsets Vitis HLS gives the kernel. Writing ap_start runs the
C++ function, on samples from `source`, before the write returns: C simulation has no clock, so
there is no such thing as busy here, and nothing can arrive too late.
"""
from __future__ import annotations

import argparse
import ctypes
import functools
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3] / "capstone" / "model")]
import acceptance  # noqa: E402
import hls_map  # noqa: E402
import hlslab  # noqa: E402
import regs  # noqa: E402
import spectrum_model as model  # noqa: E402

STALE = 64                      # the same number as in spectrum_hls.h
SEED = 140


@functools.lru_cache(maxsize=None)
def library() -> ctypes.CDLL:
    """The kernels as a shared library, compiled with the flags of every other lab."""
    out = HERE / "build" / "csim.so"
    out.parent.mkdir(exist_ok=True)
    files = [HERE / "src" / "spectrum_hls.cpp", HERE / "tb" / "csim_api.cpp"]
    cmd = [hlslab.CXX, *hlslab.FLAGS, "-O2", "-shared", "-fPIC", *hlslab.includes(HERE), *map(str, files), "-o", str(out)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"g++ says:\n{done.stderr[:4000]}")
    lib = ctypes.CDLL(str(out))
    lib.csim_spectrum.argtypes = [np.ctypeslib.ndpointer(np.int16, flags="C"), ctypes.c_long, ctypes.c_uint, ctypes.c_uint,
                                  np.ctypeslib.ndpointer(np.uint64, flags="C"), np.ctypeslib.ndpointer(np.uint32, flags="C")]
    return lib


class CsimIp:
    """The kernel's own register window. `source(count)` returns I and Q, as integers."""

    def __init__(self, source):
        self.source = source
        self.memory = np.zeros(4096, np.uint64)
        self.outputs = np.zeros(4, np.uint32)
        self.inputs = {hls_map.AVG_LOG2: 0, hls_map.CLEAR: 0}
        self.calls = 0

    def read(self, offset: int) -> int:
        if offset == hls_map.AP_CTRL:
            return hls_map.AP_IDLE
        if offset >= hls_map.POWER:
            return int(self.array[offset // 4])
        out = [hls_map.ID, hls_map.SEEN, hls_map.FRAMES, hls_map.PEAK_BIN]
        return int(self.outputs[out.index(offset)]) if offset in out else self.inputs.get(offset, 0)

    def write(self, offset: int, value: int) -> None:
        if offset in self.inputs:
            self.inputs[offset] = value
        elif offset == hls_map.AP_CTRL and value & hls_map.AP_START:
            k, clear = self.inputs[hls_map.AVG_LOG2], self.inputs[hls_map.CLEAR]
            count = 0 if clear else STALE + (4096 << min(k, 16))
            iq = np.zeros((count, 2), np.int16)
            if count:
                iq[:, 0], iq[:, 1] = self.source(count)
            library().csim_spectrum(iq, count, k, clear, self.memory, self.outputs)
            self.calls += 1

    @property
    def array(self) -> np.ndarray:
        """The whole window as 32-bit words, like PYNQ's MMIO.array."""
        words = np.zeros(0x10000 // 4, np.uint32)
        words[hls_map.POWER // 4 :] = regs.power_to_words(self.memory)
        return words


def signal(tones: list[tuple[float, float]]):
    """A source of simulated converter samples: tones in MHz and amplitude, in noise. Each call goes on
    with new noise, as a converter does."""
    seeds = iter(range(SEED, SEED + 1000))
    return lambda count: model.simulate(tones, count, seed=next(seeds))


def measure(tones: list[tuple[float, float]], avg_log2: int) -> np.ndarray:
    return regs.Spectrum(hls_map.CapstoneMap(CsimIp(signal(tones)))).measure(avg_log2)


def capture(amp: float = 0.25) -> acceptance.Capture:
    """The measurements of the acceptance tests, each one made by the C++ kernel."""
    cap = acceptance.Capture(flow="c140-hls, C simulation", source="simulated samples, HLS kernel compiled with g++")
    spec = regs.Spectrum(hls_map.CapstoneMap(CsimIp(signal([(1300.0, amp)]))))
    cap.identity(spec.bus.read(regs.ID))
    cap.tone(spec.measure(4), acceptance.lab_101_level(1300.0, amp))
    pair = (1299.85, 1300.15)
    cap.two_tones(measure([(f, amp / 2) for f in pair], 4), pair)
    cap.floor(measure([], 0), measure([], 8))
    return cap                  # no soak: 60 seconds are something only a clock can measure


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--save", type=Path, metavar="FOLDER")
    args = ap.parse_args()
    cap = capture()
    if args.save:
        cap.save(args.save)
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    return 0 if all(v.passed for v in verdicts[:5]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
