# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Time the same filter in Python, NumPy, SciPy and C on this machine.

    python3 bench.py                 one table, 65536 samples per block
    python3 bench.py --block 4096
    python3 bench.py --sweep         rates for blocks from 64 to 65,536 samples
    python3 bench.py --json out.json

Rules of the house:
  1. Nothing is timed until it has matched the frozen golden vectors. A version
     that fails is listed as wrong and gets no number.
  2. Each time is the best of many short runs. Other programs can only make a run
     slower, so the fastest is the closest to what the code can do.
  3. The output is used, so no compiler can throw the work away.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f8lab  # noqa: E402

H = np.array(f8lab.read_hex(f8lab.VECTORS / "h.hex", 16), dtype=np.int16)
N_TAPS, SHIFT = len(H), 17


def finish(acc: np.ndarray) -> np.ndarray:
    """Round and clamp, as the golden model does."""
    return np.clip((acc + (1 << (SHIFT - 1))) >> SHIFT, -32768, 32767).astype(np.int16)


def python_loop(x: np.ndarray) -> list[int]:
    h = H.tolist()
    line = [0] * N_TAPS
    out = []
    for v in x.tolist():
        line = [v] + line[:-1]
        acc = 0
        for a, b in zip(h, line):
            acc += a * b
        out.append(max(-32768, min(32767, (acc + 65536) >> 17)))
    return out


def numpy_int64(x: np.ndarray) -> np.ndarray:
    return finish(np.convolve(x.astype(np.int64), H.astype(np.int64))[: len(x)])


def numpy_float64(x: np.ndarray) -> np.ndarray:
    """A double holds integers up to 2**53 exactly, so this is bit-true too."""
    return finish(np.convolve(x.astype(np.float64), H.astype(np.float64))[: len(x)].astype(np.int64))


def scipy_lfilter(x: np.ndarray) -> np.ndarray:
    from scipy.signal import lfilter

    return finish(lfilter(H.astype(np.float64), [1.0], x.astype(np.float64)).astype(np.int64))


def compiler() -> str | None:
    return os.environ.get("CC") or shutil.which("gcc") or shutil.which("cc")


def build_c(flags: list[str], name: str) -> ctypes.CDLL:
    out = LAB / "build"
    out.mkdir(exist_ok=True)
    lib = out / f"{name}.so"
    extra = os.environ.get("CFLAGS", "").split()          # make bench CFLAGS=-mprefer-vector-width=512
    subprocess.run([compiler(), *flags, *extra, "-std=c11", "-Wall", "-Wextra", "-fPIC", "-shared", str(LAB / "fir.c"), "-o", str(lib)], check=True)
    return ctypes.CDLL(str(lib))


def c_version(lib: ctypes.CDLL, function: str):
    f = getattr(lib, function)
    f.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    f.restype = None

    def run(x: np.ndarray) -> np.ndarray:
        padded = np.concatenate([np.zeros(N_TAPS - 1, dtype=np.int16), x])
        y = np.empty(len(x), dtype=np.int16)
        f(padded[N_TAPS - 1 :].ctypes.data, H.ctypes.data, y.ctypes.data, len(x))
        return y

    return run


def versions() -> dict:
    v = {
        "Python loop": python_loop,
        "np.convolve, int64": numpy_int64,
        "np.convolve, float64": numpy_float64,
    }
    try:
        import scipy.signal  # noqa: F401

        v["scipy lfilter, float64"] = scipy_lfilter
    except ImportError:
        pass
    if compiler():
        v["C, 64-bit sum, -O2"] = c_version(build_c(["-O2"], "o2"), "fir_i64")
        try:
            fast = build_c(["-O3", "-march=native"], "o3")
        except subprocess.CalledProcessError:            # some compilers do not know "native"
            fast = build_c(["-O3"], "o3")
        v["C, 64-bit sum, -O3 native"] = c_version(fast, "fir_i64")
        v["C, sum in parts, -O3 native"] = c_version(fast, "fir_parts")
        v["C, 32-bit sum, -O3 native"] = c_version(fast, "fir_i32")
    return v


def is_bit_true(f) -> bool:
    x = np.array(f8lab.read_hex(f8lab.VECTORS / "x.hex", 16), dtype=np.int16)
    y = f8lab.read_hex(f8lab.VECTORS / "y.hex", 16)
    got = [int(a) for a in f(x)]
    return len(got) == len(y) > 0 and got == y


def best_time(f, x: np.ndarray, budget: float = 1.0) -> float:
    """The fastest of as many runs as fit in the budget, in seconds, and at least three."""
    best, start, runs = float("inf"), time.perf_counter(), 0
    while runs < 3 or time.perf_counter() - start < budget:
        t0 = time.perf_counter()
        f(x)
        best = min(best, time.perf_counter() - t0)
        runs += 1
    return best


def block(n: int) -> np.ndarray:
    return np.random.default_rng(7).integers(-8192, 8192, size=n).astype(np.int16)


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def table(n: int, budget: float) -> dict[str, float | None]:
    """Million samples per second for each version, or None if it is not bit-true."""
    out: dict[str, float | None] = {}
    for name, f in versions().items():
        size = min(n, 500) if name == "Python loop" else n      # it is slow: a short block will do
        out[name] = size / best_time(f, block(size), budget) / 1e6 if is_bit_true(f) else None
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--block", type=int, default=65536)
    ap.add_argument("--budget", type=float, default=1.0, help="seconds to spend on each version")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    load = f"{os.getloadavg()[0]:.1f}" if hasattr(os, "getloadavg") else "unknown"
    print(f"{cpu_name()}, {os.cpu_count()} cores, NumPy {np.__version__}, load average {load}")
    sizes = [2**k for k in range(6, 17, 2)] if args.sweep else [args.block]
    results = {n: table(n, args.budget) for n in sizes}
    names = list(results[sizes[0]])
    print(f"{'million samples per second':28}" + "".join(f"{n:>10}" for n in sizes))
    for name in names:
        print(f"{name:28}" + "".join(f"{'wrong':>10}" if results[n][name] is None else f"{results[n][name]:10.3g}" for n in sizes))
    for label, clock, spc in (("FPGA, 1 per clock", 300e6, 1), ("FPGA, 4 per clock", 300e6, 4)):
        print(f"{label:28}" + "".join(f"{clock * spc / 1e6:10.3g}" for _ in sizes) + "   computed, at 300 MHz")
    if args.json:
        args.json.write_text(json.dumps({"cpu": cpu_name(), "numpy": np.__version__, "msps": {str(k): v for k, v in results.items()}}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
