# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make every figure in F8 from the course's own models. Run from anywhere:

    python3 courses/f8-numpy-to-fpga/figures/make_figures.py

bench-measured.json is the one input that is not computed here: it is what
labs/benchmark/bench.py --sweep --json measured on the workspace the lesson names.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(LABS / "word-lengths"), str(LABS / "golden-model"), str(LABS / "fm-receiver"), str(LABS)]

import f8lab  # noqa: E402
import fixed  # noqa: E402


def r(v, digits: int = 3) -> list:
    return [None if not np.isfinite(a) else round(float(a), digits) for a in np.asarray(v, dtype=float)]


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}.json: {sum(len(s['y']) for s in fig['series'])} points")


def spectrum(x: np.ndarray, fs: float, n: int, full: float) -> tuple[np.ndarray, np.ndarray]:
    """Averaged, Hann-windowed spectrum in dB relative to a tone of amplitude `full`."""
    w = np.hanning(n + 1)[:-1]
    real = np.isrealobj(x)
    frames = [x[i : i + n] * w for i in range(0, len(x) - n + 1, n // 2)]
    p = np.mean([np.abs(np.fft.fft(f)) ** 2 for f in frames], axis=0) / (w.sum() * full) ** 2
    if real:
        return np.arange(n // 2) * fs / n, 10 * np.log10(4 * p[: n // 2] + 1e-20)
    return (np.arange(n) - n // 2) * fs / n, 10 * np.log10(np.fft.fftshift(p) + 1e-20)


# ---------------------------------------------------------------- module 1
def block_edges() -> None:
    first = f8lab.load(LABS / "first-port" / "smooth_numpy.py", "f8_smooth")
    broken = f8lab.load(LABS / "first-port" / "work" / "stream.py", "f8_broken_stream")
    x = np.round(100 * np.sin(2 * np.pi * np.arange(512) / 90 + 1)).astype(int)
    f = broken.BlockFilter()
    got = np.concatenate([f.process(x[i : i + 128]) for i in range(0, len(x), 128)])
    save("block-edges", {
        "settings": "SINE, AMPLITUDE 100 · 512 SAMPLES · SENT AS 4 BLOCKS",
        "x": {"label": "Sample", "min": 0, "max": 511}, "y": {"label": "Output minus expected output", "min": -80, "max": 80},
        "series": [{"name": "error", "x0": 0, "dx": 1, "y": r(got - first.smooth(x), 0), "style": "stem"}],
    })


# ---------------------------------------------------------------- module 2
def wrap_or_clamp() -> None:
    n = np.arange(240)
    want = 1.15 * 32767 * np.sin(2 * np.pi * n / 120)
    v = np.floor(want + 0.5).astype(np.int64)
    save("wrap-or-clamp", {
        "settings": "SINE AT 1.15 OF FULL SCALE · 16-BIT OUTPUT",
        "x": {"label": "Sample", "min": 0, "max": 239}, "y": {"label": "Output", "min": -40000, "max": 40000},
        "series": [
            {"name": "astype(np.int16)", "x0": 0, "dx": 1, "y": r(v.astype(np.int16), 0)},
            {"name": "clip first", "x0": 0, "dx": 1, "y": r(np.clip(v, -32768, 32767), 0), "dash": True},
        ],
        "lines": [{"y": 32767, "label": "largest 16-bit value"}, {"y": -32768}],
    })


# ---------------------------------------------------------------- module 3
def word_lengths() -> None:
    x = fixed.scene("normal")
    bits = list(range(8, 25))
    taps = [fixed.snr_db(x, fixed.Formats(h_bits=b, h_frac=b + 1, y_bits=16, y_frac=15, acc_bits=48)) for b in bits]
    wide = [fixed.snr_db(x, fixed.Formats(h_bits=b, h_frac=b + 1, y_bits=24, y_frac=23, acc_bits=54)) for b in bits]
    save("snr-vs-tap-bits", {
        "settings": "NORMAL SCENE, −20 dBFS RMS · 31 TAPS · SIMULATED",
        "x": {"label": "Bits in each tap", "min": 8, "max": 24}, "y": {"label": "Output to error (dB)", "min": 40, "max": 140},
        "series": [{"name": "24-bit output", "x": bits, "y": r(wide, 1)}, {"name": "16-bit output", "x": bits, "y": r(taps, 1)}],
        "lines": [{"y": 80, "label": "specification"}],
    })
    levels = np.arange(-60, 0.1, 2)
    labels = {"rounded": "34-bit sum, clamped", "12-bit output": "12-bit output", "32-bit sum": "32-bit sum"}
    save("snr-vs-level", {
        "settings": "31 TAPS · 16-BIT INPUT · SIMULATED",
        "x": {"label": "Input level (dBFS rms)", "min": -60, "max": 0}, "y": {"label": "Output to error (dB)", "min": -5, "max": 95},
        "series": [{"name": labels[k], "x": r(levels, 0), "y": r([fixed.level_snr(a, fixed.CASES[k]) for a in levels], 1)} for k in labels],
    })
    x = fixed.scene("normal", n=600, seed=21)
    e = (fixed.fir_fixed(x, fixed.Formats()) - fixed.reference(x)) * 2**15
    f = (fixed.fir_fixed(x, fixed.Formats(rounding="floor")) - fixed.reference(x)) * 2**15
    save("error-rounding", {
        "settings": "NORMAL SCENE · 16-BIT OUTPUT · SIMULATED",
        "x": {"label": "Output sample", "min": 0, "max": 599}, "y": {"label": "Error (LSB)", "min": -1.5, "max": 1.5},
        "series": [{"name": "rounded", "x0": 0, "dx": 1, "y": r(e), "style": "points"}, {"name": "low bits dropped", "x0": 0, "dx": 1, "y": r(f), "style": "points"}],
    })
    x = fixed.scene("loud", n=600, seed=21)
    e = (fixed.fir_fixed(x, fixed.Formats(acc_bits=33)) - fixed.reference(x)) * 2**15
    save("error-wrapped", {
        "settings": "LOUD SCENE · 16-BIT OUTPUT · SIMULATED",
        "x": {"label": "Output sample", "min": 0, "max": 599}, "y": {"label": "Error (LSB)", "min": -80000, "max": 80000},
        "series": [{"name": "error", "x0": 0, "dx": 1, "y": r(e, 1), "style": "points"}],
    })


# ---------------------------------------------------------------- module 5
def late_by_one() -> None:
    x = f8lab.read_hex(f8lab.VECTORS / "x.hex", 16)
    y = np.array(f8lab.read_hex(f8lab.VECTORS / "y.hex", 16))
    start = 317 + 60                                      # inside the tone part
    want, got = y[start : start + 90], y[start - 1 : start + 89]
    assert len(x) == len(y)
    save("late-by-one", {
        "settings": "TONE PART OF THE FROZEN VECTORS · 90 OUTPUTS",
        "x": {"label": "Output number", "min": 0, "max": 89}, "y": {"label": "Value", "min": -9500, "max": 9500},
        "series": [{"name": "golden", "x0": 0, "dx": 1, "y": r(want, 0)}, {"name": "RTL", "x0": 0, "dx": 1, "y": r(got, 0), "dash": True},
                   {"name": "difference", "x0": 0, "dx": 1, "y": r(got - want, 0), "style": "points"}],
    })


# ---------------------------------------------------------------- module 6
def lanes_apart() -> None:
    """The response of four filters that each see every fourth sample, from their own outputs."""
    golden = f8lab.golden()
    h = np.array(f8lab.read_hex(f8lab.VECTORS / "h.hex", 16))
    f = np.arange(0, 0.5001, 0.005)
    n = np.arange(1600)
    right, apart = [], []
    for fr in f:
        x = np.floor(20000 * np.cos(2 * np.pi * fr * n + 0.3) + 0.5).astype(np.int64)
        y = golden.fir_golden(x, h)
        z = np.zeros(len(x), dtype=np.int64)
        for lane in range(4):
            z[lane::4] = golden.fir_golden(x[lane::4], h)
        rms = np.sqrt(np.mean(x[200:].astype(float) ** 2))
        right.append(20 * np.log10(np.sqrt(np.mean(y[200:].astype(float) ** 2)) / rms + 1e-6))
        apart.append(20 * np.log10(np.sqrt(np.mean(z[200:].astype(float) ** 2)) / rms + 1e-6))
    save("lanes-apart", {
        "settings": "31 TAPS · FOUR SAMPLES PER CLOCK · GAIN OF A SINE, SIMULATED",
        "x": {"label": "Frequency (fraction of the sample rate)", "min": 0, "max": 0.5}, "y": {"label": "Gain (dB)", "min": -75, "max": 8},
        "series": [{"name": "measured", "x": r(f), "y": r(apart, 1)}, {"name": "designed", "x": r(f), "y": r(right, 1), "dash": True}],
    })


# ---------------------------------------------------------------- module 7
def benchmark() -> None:
    data = json.loads((HERE / "bench-measured.json").read_text(encoding="utf-8"))["msps"]
    sizes = [int(k) for k in data]
    names = ["C, sum in parts, -O3 native", "C, 64-bit sum, -O3 native", "np.convolve, float64", "Python loop"]
    series = [{"name": "FPGA, 4 per clock (computed)", "x": sizes, "y": [1200] * len(sizes), "dash": True}, {"name": "FPGA, 1 per clock (computed)", "x": sizes, "y": [300] * len(sizes), "dash": True}]
    series += [{"name": n.replace("-O3 native", "-O3"), "x": sizes, "y": r([data[str(s)][n] for s in sizes], 2)} for n in names]
    save("bench-rates", {
        "settings": "31-TAP FILTER · ONE 2.6 GHz XEON CORE, MEASURED · FPGA AT 300 MHz, COMPUTED",
        "x": {"label": "Samples per block", "min": 64, "max": 65536, "log": True}, "y": {"label": "Million samples per second", "min": 0.1, "max": 3000, "log": True},
        "series": series,
    })
    speed = f8lab.load(LABS / "benchmark" / "solution" / "speedup.py", "f8_speedup")
    n = np.unique(np.round(np.logspace(2, 6, 60)).astype(int))
    save("break-even", {
        "settings": "PROCESSOR 310 MSPS · FILTER AND LINK 1200 MSPS · COMPUTED",
        "x": {"label": "Samples per block", "min": 100, "max": 1e6, "log": True}, "y": {"label": "Time per block (µs)", "min": 0.5, "max": 20000, "log": True},
        "series": [{"name": "processor", "x": n.tolist(), "y": r(n / 310e6 * 1e6)},
                   {"name": "FPGA, 10 µs to set up", "x": n.tolist(), "y": r([1e6 * speed.offload_time(int(k), speed.fpga_block_time(int(k), 300e6, 4, 8), 2.4e9, 10e-6) for k in n])},
                   {"name": "FPGA, 200 µs to set up", "x": n.tolist(), "y": r([1e6 * speed.offload_time(int(k), speed.fpga_block_time(int(k), 300e6, 4, 8), 2.4e9, 200e-6) for k in n])}],
    })


# ---------------------------------------------------------------- module 9
def receiver() -> None:
    import golden as fm
    import scene

    i, q = scene.make(0.05)
    out = fm.receive(i, q)
    f, p = spectrum(i + 1j * q, scene.FS, 2048, 2.0**15)
    save("fm-input", {
        "settings": "CF 0 Hz · SPAN 1.92 MHz · RBW 1.4 kHz · SIMULATED",
        "x": {"label": "Frequency (kHz)", "min": -960, "max": 960}, "y": {"label": "dBFS per bin", "min": -100, "max": 0},
        "series": [{"name": "input", "x": r(f / 1e3, 1), "y": r(p, 1)}],
        "bands": [{"x0": 250 - 120, "x1": 250 + 120, "label": "wanted"}],
    })
    f, p = spectrum(out["disc"][2000:].astype(float), fm.FS_IF, 2400, 20480.0)
    save("fm-multiplex", {
        "settings": "SPAN 120 kHz · RBW 150 Hz · 0 dB IS 75 kHz DEVIATION · SIMULATED",
        "x": {"label": "Frequency (kHz)", "min": 0, "max": 120}, "y": {"label": "dB", "min": -90, "max": 0},
        "series": [{"name": "discriminator output", "x": r(f / 1e3, 2), "y": r(p, 1)}],
        "marks": [{"x": 19, "y": -20, "label": "pilot"}, {"x": 40.5, "y": -14, "label": "stereo difference"}],
    })
    f, p = spectrum(out["audio"][480:].astype(float), fm.FS_AUDIO, 960, 2.0**15)
    save("fm-audio", {
        "settings": "SPAN 24 kHz · RBW 75 Hz · SIMULATED, BIT-TRUE TO THE RTL",
        "x": {"label": "Frequency (kHz)", "min": 0, "max": 24}, "y": {"label": "dBFS", "min": -130, "max": 0},
        "series": [{"name": "audio", "x": r(f / 1e3, 2), "y": r(p, 1)}],
    })
    # The phase difference kept in more than 16 bits, so that it cannot wrap.
    phase = fm.cordic_phase(out["chan_i"], out["chan_q"])
    wide = np.diff(phase)[3000:3600]
    save("fm-no-wrap", {
        "settings": "240 kSPS · 2.5 ms · SIMULATED",
        "x": {"label": "Sample", "min": 0, "max": 599}, "y": {"label": "Discriminator output", "min": -75000, "max": 75000},
        "series": [{"name": "output", "x0": 0, "dx": 1, "y": r(wide, 0)}],
    })
    # De-emphasis with and without extra bits: a step down to 3, then silence.
    step = np.r_[np.full(10, 2000), np.zeros(50, dtype=int)]

    def sticky(frac: int) -> list[float]:
        s, y = 0, []
        for v in step.tolist():
            s += (((v << frac) - s) * fm.ALPHA + (1 << 15)) >> 16
            y.append(s / 2**frac)
        return y

    save("deemphasis-sticks", {
        "settings": "DE-EMPHASIS · 48 kSPS · INPUT GOES FROM 2000 TO 0 AT SAMPLE 10",
        "x": {"label": "Sample", "min": 18, "max": 59}, "y": {"label": "Output (LSB)", "min": -1, "max": 30},
        "series": [{"name": "no extra bits", "x0": 0, "dx": 1, "y": r(sticky(0)), "style": "step"}, {"name": "8 extra bits", "x0": 0, "dx": 1, "y": r(sticky(8)), "style": "line"}],
    })
    print("  sticks at", sticky(0)[-1], "and", sticky(8)[-1])


if __name__ == "__main__":
    for make in (block_edges, wrap_or_clamp, word_lengths, late_by_one, lanes_apart, benchmark, receiver):
        make()
