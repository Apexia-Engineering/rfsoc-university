#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Figures and tables for 140 modules 8 to 13. All data is simulated.

    python3 make_figures_b.py            write the JSON files for <Plot>
    python3 make_figures_b.py --tables   print the numbers the lessons quote

The kernels agree with these NumPy models bit for bit (the labs' tests), so the models stand in for them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
sys.path[:0] = [str(HERE.parents[2] / "capstone" / "model"), str(LABS / "tuner-kernels"), str(LABS / "dataflow-time")]
import dataflow_time as dt  # noqa: E402
import spectrum_model as golden  # noqa: E402
import tuner_model as tuner  # noqa: E402

sys.path.insert(0, str(LABS / "channelizer"))
import model as channel  # noqa: E402

N = golden.NFFT


def save(name: str, fig: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(fig, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(name, sum(len(s["y"]) for s in fig["series"]), "points")


def r(v, digits: int = 2) -> list[float]:
    return [round(float(x), digits) for x in np.asarray(v)]


def spectrum(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    w = np.kaiser(len(x), 20.0)
    s = np.fft.fftshift(np.fft.fft(x * w)) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(len(x), 1 / fs)), 20 * np.log10(np.abs(s) + 1e-12)


def peaks(f: np.ndarray, y: np.ndarray, groups: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    """The highest point of each group, as a peak detector shows it."""
    n = len(y) // groups
    yy = y[: n * groups].reshape(groups, n)
    k = yy.argmax(axis=1) + np.arange(groups) * n
    return f[k], y[k]


# ---------------------------------------------------------------- module 8
def nco_spurs() -> None:
    c, s = tuner.nco(tuner.tuning_word(13.37), 16384)
    f, y = peaks(*spectrum((c + 1j * s) / 2**16, tuner.FS))
    save("m08-spurs", {
        "settings": "13.37 MHz AT 307.2 MSPS · 12 PHASE BITS · 18-BIT OUTPUT · SIMULATED",
        "x": {"label": "Frequency (MHz)", "min": -153.6, "max": 153.6},
        "y": {"label": "dBc", "min": -130, "max": 5},
        "series": [{"x": r(f), "y": r(y, 1)}],
        "lines": [{"y": -72.2, "label": "−6.02 × 12"}],
    })


def late_mixer(i, q, step: int) -> np.ndarray:
    c, s = tuner.nco(step, len(i))
    late = np.concatenate([[0], s[:-1]])
    bi, bq = tuner.mixer(i, q, c, late)
    return (tuner.fir(bi) + 1j * tuner.fir(bq)) / 2**16


def image() -> None:
    i, q = tuner.tone(3.072 - 9.0, 0.7, 8192)
    step = tuner.tuning_word(3.072)
    bi, bq = tuner.tuner(i, q, step)
    series = []
    for name, x in (("sine one sample late", late_mixer(i, q, step)), ("healthy", (bi + 1j * bq) / 2**16)):
        f, y = peaks(*spectrum(x[64:], tuner.FS), 1016)
        series.append({"name": name, "x": r(f), "y": r(y, 1)})
    save("m08-image", {
        "settings": "OSCILLATOR 3.072 MHz · TONE AT −5.928 MHz · SIMULATED",
        "x": {"label": "Frequency after the mixer (MHz)", "min": -40, "max": 40},
        "y": {"label": "dBFS", "min": -140, "max": 5},
        "series": series,
    })


# ---------------------------------------------------------------- module 9
def relative_error(amp: float) -> float:
    i, q = golden.simulate([(1300.0, amp)], N)
    re, im = golden.apply_window(i, q)
    gr, gi = golden.fft_fixed(re, im)
    ref = np.fft.fft(re + 1j * im) / N
    return float(10 * np.log10(np.sum(np.abs(gr + 1j * gi - ref) ** 2) / np.sum(np.abs(ref) ** 2)))


def narrow_accumulator(bits: int = 56, amp: float = 0.9) -> list[tuple[int, float]]:
    """A plain sum of 2^k powers in `bits` bits, divided by 2^k afterwards in software."""
    i, q = golden.simulate([(golden.NCO + 949 * 0.075, amp)], N, noise_dbfs=None)
    p = int(golden.power(*golden.fft_fixed(*golden.apply_window(i, q)))[949])
    full = (2**22 * golden.coherent_gain()) ** 2
    return [(k, 10 * np.log10(((p << k) % (1 << bits)) / 2**k / full)) for k in range(17)]


# ---------------------------------------------------------------- module 10
def channel_response() -> None:
    h = channel.prototype() / 2**17 / channel.M
    f = np.arange(-4096, 4096) * channel.FS / 65536 * 2
    series = []
    for k in (2, 3, 4):
        y = np.abs(np.exp(-2j * np.pi * np.outer((f + 57.6 - channel.centre_mhz(k)) / channel.FS, np.arange(len(h)))) @ h)
        x, y = peaks(f + 57.6, 20 * np.log10(y + 1e-12))
        series.append({"name": f"channel {k}", "x": r(x), "y": r(y, 1)})
    save("m10-response", {
        "settings": "16 CHANNELS OF 19.2 MHz · 8 TAPS PER BRANCH · FROM THE TAPS",
        "x": {"label": "Frequency (MHz)", "min": 17, "max": 98},
        "y": {"label": "dB", "min": -110, "max": 5},
        "series": series,
    })


def levels(i, q, commutator: str) -> np.ndarray:
    y = channel.channelize(i, q, commutator)[16:] / 2**22
    return 10 * np.log10(np.mean(np.abs(y) ** 2, axis=0) + 1e-15)


def commutator() -> None:
    i, q = channel.tone(59.5, 0.5, 16 * 128)
    save("m10-commutator", {
        "settings": "TONE AT 59.5 MHz, −6 dBFS · SIMULATED",
        "x": {"label": "Channel", "min": -0.5, "max": 15.5},
        "y": {"label": "Level (dBFS)", "min": -115, "max": 0},
        "series": [{"name": "design A", "x": list(range(16)), "y": r(levels(i, q, "wrong"), 1), "style": "points"},
                   {"name": "design B", "x": list(range(16)), "y": r(levels(i, q, "right"), 1), "style": "points"}],
    })


# ---------------------------------------------------------------- module 11
def stale_frame(stale: int) -> np.ndarray:
    """One frame whose first `stale` samples are from long ago."""
    i, q = golden.simulate([(1300.0, 0.25)], N + 50000, seed=11)
    pick = np.r_[0:stale, 50000 + stale : 50000 + N]
    return golden.spectrum(golden.measure(i[pick], q[pick], 0)).dbfs


def stale() -> None:
    f = golden.spectrum(np.ones(N)).mhz
    near = (f > 1270) & (f < 1330)
    save("m11-stale", {
        "settings": "CF 1228.8 MHz · SPAN 307.2 MHz · RBW 112.5 kHz · ONE FRAME · SIMULATED",
        "x": {"label": "RF frequency (MHz)", "min": 1270, "max": 1330},
        "y": {"label": "Level (dBFS)", "min": -125, "max": 0},
        "series": [{"name": "first run after a pause", "x": r(f[near]), "y": r(np.maximum(stale_frame(1024)[near], -130), 1)},
                   {"name": "second run", "x": r(f[near]), "y": r(np.maximum(stale_frame(0)[near], -130), 1)}],
    })


def every_second_sample() -> tuple[float, float]:
    """What the analyzer shows when a kernel with II = 2 takes only half of the samples."""
    i, q = golden.simulate([(1300.0, 0.25)], 2 * 16 * N)
    return golden.spectrum(golden.measure(i[::2], q[::2], 4)).peak()


def short_fifo(blocks: int, overhead: int = 12, block: int = 4096, depth: int = 1024) -> int:
    """Samples lost by a kernel that rests `overhead` clocks after each block, behind a FIFO."""
    level = lost = 0
    for _ in range(blocks):
        level += overhead                                    # the converter goes on while the kernel rests
        lost += max(0, level - depth)
        level = min(level, depth)
    return lost


# ---------------------------------------------------------------- module 12
def tone() -> None:
    i, q = golden.simulate([(1300.0, 0.25)], 16 * N)
    s = golden.spectrum(golden.measure(i, q, 4))
    f, y = peaks(s.mhz, np.maximum(s.dbfs, -130), 2048)
    save("m12-tone", {
        "settings": "CF 1228.8 MHz · SPAN 307.2 MHz · RBW 112.5 kHz · AVG 16 · SIMULATED",
        "x": {"label": "RF frequency (MHz)", "min": 1075.2, "max": 1382.4},
        "y": {"label": "Level (dBFS)", "min": -120, "max": 0},
        "series": [{"x": r(f), "y": r(y, 1)}],
    })


# ---------------------------------------------------------------- module 13
def timeline() -> None:
    loops, x = [dt.Loop(1024)] * 3, dt.Loop(1024).cycles
    rows = []
    for name, base, starts in (("ping-pong buffers", 4, [0, x + 1, 2 * x + 2]), ("FIFOs", 0, [0, 11, 22])):
        px, py = [], []
        for k, t in enumerate(starts):
            px += [t, t + x, t + x]
            py += [base + 3 - k, base + 3 - k, None]
        rows.append((name, px, py))
    save("m13-timeline", {
        "settings": "THREE LOOPS OF 1024 TURNS, II 1 · ONE CALL · FROM THE MODEL IN labs/dataflow-time",
        "x": {"label": "Clock cycles", "min": 0, "max": 3200},
        "y": {"label": "Loops 1 to 3, from the top", "min": 0, "max": 8, "ticks": []},
        "aspect": 2.6,
        "series": [{"name": n, "x": a, "y": b} for n, a, b in rows],
    })
    assert dt.pipo(loops) == 3 * x + 2


def dc_line() -> tuple[float, float]:
    """Noise, cut to 16 bits by AP_TRN and by AP_RND_CONV: the level of the line at the centre."""
    rng = np.random.default_rng(13)
    wide = np.round(rng.standard_normal((2, 256 * N)) * 3.3 * 2**8).astype(np.int64)   # 8 more bits
    out = []
    for cut in (wide >> 8, golden.round_even_shift(wide, 8)):
        s = golden.spectrum(golden.measure(cut[0], cut[1], 8))
        out.append((float(s.dbfs[N // 2]), float(np.median(s.dbfs))))
    return out


def tables() -> None:
    print("module 9: golden model against NumPy for a tone in noise of -69 dBFS")
    for a in (1.0, 0.25, 0.025, 0.0025):
        print(f"  {20 * np.log10(a):6.1f} dBFS  {relative_error(a):7.1f} dB")
    print("module 9: 56-bit accumulator, tone at", round(20 * np.log10(0.9), 2), "dBFS")
    print("  ", [(k, round(v, 1)) for k, v in narrow_accumulator()])
    for f in (59.5, 67.2):
        i, q = channel.tone(f, 0.5, 16 * 128)
        print("module 10:", f, "right", r(levels(i, q, "right"), 1), "wrong", r(levels(i, q, "wrong"), 1))
    print("module 11: stale samples, level 2 MHz from the tone:", [(n, round(float(stale_frame(n)[np.argmin(np.abs(golden.spectrum(np.ones(N)).mhz - 1298.0))]), 1)) for n in (0, 2, 64, 1024)])
    print("module 11: FIFO", [(b, short_fifo(b)) for b in (16, 64, 85, 86, 128, 1024)])
    print("module 12: every second sample:", every_second_sample())
    print("module 13: line at 0 Hz and median floor, AP_TRN and AP_RND_CONV:", dc_line())


if __name__ == "__main__":
    if "--tables" in sys.argv:
        tables()
    else:
        for make in (nco_spurs, image, channel_response, commutator, stale, tone, timeline):
            make()
