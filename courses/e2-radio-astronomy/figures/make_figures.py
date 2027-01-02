#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the figures and the worked evidence of E2. Everything is simulated, from fixed seeds.

    python3 figures/make_figures.py

Writes the JSON files next to this script and prints the numbers that the lessons quote.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABS = HERE.parent / "labs"
os.environ["E2_SRC"] = "solution"
for lab in ("radiometer", "spectrometer", "fx-correlator", "rfi", "xengine", "two-input"):
    sys.path[:0] = [str(LABS / lab), str(LABS / lab / "solution")]
sys.path.insert(0, str(LABS))
import correlate as fx  # noqa: E402
import observe as _radiometer_or_fx  # noqa: E402,F401
import rfi  # noqa: E402
import spectrometer as sp  # noqa: E402
import survey  # noqa: E402
import telescope  # noqa: E402
import theory  # noqa: E402
import two_dishes  # noqa: E402
import two_input  # noqa: E402


def by_path(name, path):
    """Two labs have a file called observe.py, so load the one that is meant."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


radio = by_path("radio_observe", LABS / "radiometer" / "observe.py")
dishes = by_path("dishes_observe", LABS / "fx-correlator" / "observe.py")
radiometer = by_path("radiometer_solution", LABS / "radiometer" / "solution" / "radiometer.py")


def r(values, digits):
    return [None if not np.isfinite(v) else round(float(v), digits) for v in np.ravel(values)]


def save(name, data):
    (HERE / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")


def allan():
    times = np.unique(np.round(np.geomspace(1, 10_000, 33)).astype(int)) * radio.DT
    steady, drifting = radio.record(walk=0), radio.record()
    on, off = radio.switched(0.0)
    diff = radio.TSYS * (on - off) / off
    slow = np.unique(np.round(np.geomspace(1, 1000, 25)))
    save("m1-allan", {
        "settings": "SYSTEM 50 K · BANDWIDTH 1 MHz · 4 HOURS · SIMULATED",
        "x": {"label": "averaging time (s)", "log": True, "min": 0.1, "max": 1000},
        "y": {"label": "Allan deviation (mK)", "log": True, "min": 1, "max": 300},
        "series": [
            {"name": "total power", "x": r(times, 1), "y": r([1e3 * radiometer.allan_deviation(drifting, int(round(t / radio.DT))) for t in times], 2)},
            {"name": "same, steady gain", "x": r(times, 1), "y": r([1e3 * radiometer.allan_deviation(steady, int(round(t / radio.DT))) for t in times], 2), "style": "points"},
            {"name": "switched", "x": r(slow, 1), "y": r([1e3 * radiometer.allan_deviation(diff, int(round(t))) for t in slow], 2)},
            {"name": "radiometer equation", "x": [0.1, 1000], "y": r([1e3 * radiometer.rms_kelvin(50, 1e6, t) for t in (0.1, 1000)], 3), "dash": True}]})
    w, b = radio.WALK, radio.BW
    print(f"Allan time for 1 MHz {np.sqrt(3 / b) / w:.2f} s, for 1 GHz {np.sqrt(3 / 1e9) / w:.3f} s")


def response():
    n, step = 256, 64
    x = np.arange(0, 12 * step + 1) / step
    out = []
    for name, w in (("FFT alone", np.ones(n)), ("FFT with a Hamming window", np.hamming(n)), ("4 taps, sinc and Hamming", sp.prototype(n, 4))):
        h = np.abs(np.exp(-2j * np.pi * np.outer(x, np.arange(len(w))) / n) @ w) / w.sum()
        out.append({"name": name, "x0": 0, "dx": 1 / step, "y": r(np.maximum(20 * np.log10(h + 1e-12), -110), 1)})
        at = lambda a: 20 * np.log10(h[int(a * step)] + 1e-12)                       # noqa: E731
        far = lambda a: 20 * np.log10(h[x >= a].max())                                # noqa: E731
        print(f"{name:28s} at 0.5 {at(0.5):6.1f} dB, at 1 {at(1):6.1f}, worst from 1.5 {far(1.5):6.1f}, from 2.5 {far(2.5):6.1f}, from 10 {far(10):6.1f}")
    save("m2-response", {"settings": "ONE CHANNEL'S ANSWER TO A TONE · COMPUTED", "x": {"label": "distance from the channel's centre (channels)", "min": 0, "max": 12},
                         "y": {"label": "dB", "min": -110, "max": 0}, "bands": [{"x0": 0, "x1": 0.5, "label": "channel"}], "series": out})


def line():
    w, lo = sp.prototype(telescope.N, telescope.TAPS), telescope.LO
    on, _ = telescope.observe(True, lo, 12000, 1, w)
    off, _ = telescope.observe(False, lo, 12000, 2, w)
    f = sp.sky_frequency(telescope.N, telescope.FS, lo)
    v, t = sp.velocity_kms(f), sp.calibrate(on, off, telescope.TSYS)
    mid = np.abs(f - lo) < 1.05
    save("m2-raw", {"settings": "LO 1420.000 MHz · 512 CHANNELS OF 4.69 kHz · 2.6 s · SIMULATED",
                    "x": {"label": "frequency (MHz)"}, "y": {"label": "power (K times the receiver's gain)", "min": 0, "max": 110},
                    "marks": [{"x": 1420.311, "y": round(float(on[np.argmin(abs(f - 1420.311))]), 1), "label": "the line is here"}],
                    "series": [{"name": "on the source", "x": r(f, 4), "y": r(on, 2)}]})
    order = np.argsort(v[mid])
    show = (np.abs(v[mid][order] - 60) < 170)
    save("m2-line", {"settings": "ON MINUS OFF, DIVIDED BY OFF · 2.6 s EACH · SIMULATED",
                     "x": {"label": "velocity (km/s, positive is moving away)"}, "y": {"label": "antenna temperature (K)", "min": -3.5, "max": 5.5},
                     "series": [{"name": "measured", "x": r(v[mid][order][show], 2), "y": r(t[mid][order][show], 2), "style": "step"},
                                {"name": "put in", "x": r(v[mid][order][show], 2), "y": r(telescope.line_kelvin(v[mid][order][show]), 3)}]})
    print(f"at the line the raw spectrum rises by {100 * telescope.LINE['peak'] / telescope.TSYS:.1f} %, {10 * np.log10(1 + telescope.LINE['peak'] / telescope.TSYS):.2f} dB")


def eighth():
    """A 2048-channel spectrometer with 8 accumulators. One of them adds every spectrum twice."""
    rng = np.random.default_rng(21)
    ch = np.arange(2048)
    shape = (1 + 0.3 * np.cos(ch / 210)) / (1 + ((ch - 1000) / 930) ** 20)
    p = shape * rng.gamma(4000, 1 / 4000, 2048) + 0.002
    p[1240] *= 3.1
    p[ch % 8 == 3] *= 2
    db = 10 * np.log10(p)
    save("m2-eighth", {"settings": "CHANNELS 400 TO 480 OF 2048 · 4000 SPECTRA · SIMULATED", "x": {"label": "channel"}, "y": {"label": "power (dB)", "min": -3, "max": 6},
                       "series": [{"name": "spectrum", "x0": 400, "dx": 1, "y": r(db[400:481], 2), "style": "stem"}]})
    ratio = p[3::8] / (0.5 * (p[2::8] + p[4::8]))
    print(f"every eighth channel: {10 * np.log10(np.median(ratio)):.2f} dB above its neighbours, first ones {ch[ch % 8 == 3][50:54]}")


def phase():
    c, d, rng = fx, two_dishes.Array(), np.random.default_rng(4)
    cal = dishes.calibrate(c, d, rng)
    f = d.f / 1e6
    b = d.band
    save("m3-phase", {"settings": "150 m · 20 MHz AT 1420 MHz · BRIGHT SOURCE · SIMULATED", "x": {"label": "frequency (MHz)"}, "y": {"label": "phase of the visibility (degrees)", "min": -180, "max": 180},
                      "series": [{"name": "as measured", "x": r(f[b], 4), "y": r(np.degrees(np.angle(cal["rho"][b])), 1), "style": "points"},
                                 {"name": "after removing -127.1 ns".replace("-", "−"), "x": r(f[b], 4), "y": r(np.degrees(np.angle(c.stop(cal["rho"], d.f - d.f.mean(), cal["raw"][0])[b])), 1)}]})
    print(f"slope {cal['raw'][0] * 1e9:.2f} ns = {cal['raw'][0] * 360e6:.1f} deg per MHz, {cal['raw'][0] * 16.25e6:.2f} turns over the middle 16.25 MHz; mean |rho| {np.abs(cal['rho'][b]).mean():.3f}")


def fringes():
    """The bright source, one second at a time: delay removed, but the phase left to turn."""
    d, rng = two_dishes.Array(), np.random.default_rng(14)
    cal = dishes.calibrate(fx, d, rng)
    src, out = dishes.BRIGHT, []
    for k in range(27):
        ha = two_dishes.hour_angle(src["ha"], k)
        x1, x2 = d.capture(src["dec"], ha, src["power"], dishes.FRAMES, rng)
        rho = fx.coefficient(*dishes.correlate(fx, x1, x2, d.n)) * cal["fix"]
        out.append(fx.stop(rho, d.f - d.f.mean(), fx.geometric_delay(150, src["dec"], ha))[d.band].mean())
    for k in (0, 4, 8, 12, 16, 20, 24):
        print(f"| {k:2d} s | {abs(out[k]):.3f} | {np.degrees(np.angle(out[k])):+7.1f} |".replace("-", "−"))
    print(f"27 s together {abs(np.mean(out)):.3f}; fringe rate {theory.fringe_hz(150, d.f.mean(), src['dec'], src['ha']):.4f} Hz")


def over_one():
    """A correlator whose powers were read one channel off, at the edge of the receiver's filter."""
    rng = np.random.default_rng(31)
    n, frames, rho = 16, 20_000, 0.90
    gain = 1 / (1 + (np.arange(n + 1) / 10.0) ** 4)
    w = lambda: (rng.standard_normal((frames, n + 1)) + 1j * rng.standard_normal((frames, n + 1))) / np.sqrt(2)     # noqa: E731
    s = w()
    a, b = ((np.sqrt(rho) * s + np.sqrt(1 - rho) * w()) * np.sqrt(gain) for _ in range(2))
    v, pa, pb = fx.visibility(a, b), np.mean(np.abs(a) ** 2, axis=0), np.mean(np.abs(b) ** 2, axis=0)
    print("channel     " + "".join(f"{k + 1000:7d}" for k in range(5, 13)))
    print("coefficient " + "".join(f"{abs(v[k]) / np.sqrt(pa[k + 1] * pb[k + 1]):7.3f}" for k in range(5, 13)))
    print("as it should" + "".join(f"{abs(v[k]) / np.sqrt(pa[k] * pb[k]):7.3f}" for k in range(5, 13)))


def bits():
    rms = np.geomspace(0.2, 20, 61)
    out = [{"name": n, "x": r(rms, 3), "y": r([theory.efficiency(k, 1 / s) for s in rms], 4)}
           for n, k in (("2 bits", 4), ("3 bits", 8), ("4 bits", 16))]
    save("m3-bits", {"settings": "WEAK CORRELATION · GAUSSIAN NOISE · COMPUTED", "x": {"label": "input level (rms, in quantizer steps)", "log": True, "min": 0.2, "max": 20},
                     "y": {"label": "quantization efficiency", "min": 0.5, "max": 1}, "lines": [{"y": round(2 / np.pi, 4), "label": "1 bit"}], "series": out})


def waterfall():
    rng = np.random.default_rng(8)
    ch, count = 160, 60
    bad = {40: ("", 1.0, 1.0), 60: ("", 1.0, 0.2), 90: ("", 0.01, 20.0), 120: ("", 0.10, 2.0), 150: ("", 0.50, 2.0)}
    s1, s2 = survey.dumps(rng, channels=ch, count=count, interference=bad)
    flash = rng.standard_normal((1024, ch)) ** 2 / 2 + rng.standard_normal((1024, ch)) ** 2 / 2
    flash[500:520] *= 15
    s1[33], s2[33] = flash.sum(axis=0), (flash ** 2).sum(axis=0)
    sk = rfi.spectral_kurtosis(s1, s2, 1024)
    for name, z, lo, hi, label in (("m4-power", 10 * np.log10(s1 / 1024), -0.5, 3.5, "dB"), ("m4-kurtosis", sk, 0.6, 1.8, "kurtosis")):
        save(name, {"settings": "160 CHANNELS · 60 DUMPS OF 1024 FRAMES · SIMULATED", "x": {"label": "channel"}, "y": {"label": "dump"}, "aspect": 2.2,
                    "heat": {"z": [r(row, 2) for row in z], "x0": 0, "x1": ch, "y0": 0, "y1": count, "zmin": lo, "zmax": hi, "label": label}})


def dc():
    """Kurtosis of the lowest channels of a real input, with no offset and nothing connected."""
    rng = np.random.default_rng(17)
    n, m, count = 64, 1024, 200
    s1, s2 = np.zeros((count, n // 2 + 1)), np.zeros((count, n // 2 + 1))
    for d in range(count):
        p = np.abs(np.fft.rfft(rng.standard_normal((m, n)), axis=1)) ** 2
        s1[d], s2[d] = p.sum(axis=0), (p ** 2).sum(axis=0)
    sk = rfi.spectral_kurtosis(s1, s2, m).mean(axis=0)
    print("kurtosis of a real input, channels 0 to 4 and the last two: " + " ".join(f"{k:.3f}" for k in [*sk[:5], *sk[-2:]]))


def zones():
    f = np.arange(two_input.NFFT // 2) * two_input.FS / two_input.NFFT / 1e6
    out = []
    for name, lp in (("with a 1700 MHz low-pass filter", True), ("without it", False)):
        q = two_input.analyse(two_input.correlate(two_input.Simulated(79.0, pair="ab", lowpass=lp), "ab", 250))
        out.append({"name": name, "x": r(f[1:], 2), "y": r(np.abs(q["rho"][1:]), 3)})
    save("m5-zones", {"settings": "4000 MSPS · CABLES 79 mm APART · 4 BITS · SIMULATED", "x": {"label": "frequency (MHz)", "min": 0, "max": 2000},
                      "y": {"label": "correlation coefficient", "min": 0, "max": 1.05}, "series": out})


def terminated():
    f = np.arange(two_input.NFFT // 2) * two_input.FS / two_input.NFFT / 1e6
    res = two_input.correlate(two_input.Simulated(0.0, pair="ab", source_dbm_hz=-300.0), "ab", 250)
    q = two_input.analyse(res)
    save("m5-terminated", {"settings": "BOTH INPUTS 50 OHM · 2000 FRAMES · 4 BITS · SIMULATED", "x": {"label": "frequency (MHz)", "min": 0, "max": 2000},
                           "y": {"label": "correlation coefficient", "min": 0, "max": 1}, "lines": [{"y": round(1 / np.sqrt(res["frames"]), 3), "label": "1/√K"}],
                           "series": [{"name": "A with B", "x": r(f, 2), "y": r(np.abs(q["rho"]), 3)}]})
    for k in np.flatnonzero(np.abs(q["rho"]) > 0.1):
        print(f"  terminated: {f[k]:8.2f} MHz {abs(q['rho'][k]):.2f}")


if __name__ == "__main__":
    for make in (allan, response, line, eighth, phase, fringes, over_one, bits, waterfall, dc, zones, terminated):
        print(f"--- {make.__name__}")
        make()
