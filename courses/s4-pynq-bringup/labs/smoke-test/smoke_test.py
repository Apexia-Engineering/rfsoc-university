#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S4 smoke test: send a tone from each RF-DAC, capture every RF-ADC, check the spectra.

On the board, with the PYNQ image's base overlay and the kit's SMA cables in loopback
(run as root: a Jupyter Lab terminal already is, or use `sudo -i` over SSH):

    python3 smoke_test.py --board

Anywhere else, to watch the same checks run on simulated captures:

    python3 smoke_test.py --simulate

Both print one line per DAC and ADC pair and end with PASS or FAIL (exit code 0 or 1).
From a notebook: `import smoke_test; result = smoke_test.run_board()` returns the
measurements, and `smoke_test.spectrum(samples)` gives the frequency axis and levels.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field

import numpy as np

# The base overlay's receive path on the RFSoC 4x2 and the ZCU208 (rfsystem driver):
# each RF-ADC samples at 4915.2 MSPS, its fine mixer moves 1228.8 MHz to 0 Hz, and the
# decimate-by-2 filter hands the PL complex samples at 2457.6 MSPS.
FS = 2457.6e6          # complex sample rate seen by transfer(), in Hz
FC = 1228.8e6          # RF frequency at the centre of the captured band, in Hz
N = 4096               # samples per capture (transfer() accepts 16 to 32768)

# One tone per transmitter channel, all inside the first Nyquist zone and well inside
# the decimation filter's passband (1228.8 MHz +/- about 980 MHz).
TONES_HZ = [1000e6, 1500e6, 1200e6, 900e6]
GAIN = 0.5             # amplitude controller setting, 0 to 1

# Pass limits. They are deliberately loose: a healthy loopback clears each by tens of dB.
FREQ_TOL_BINS = 2      # the tone must land within 2 bins of where it was sent
SNR_MIN_DB = 30.0      # tone above the median noise floor of its own capture
ISOLATION_MIN_DB = 30.0  # tone on the cabled ADC above the same frequency on every other ADC
STEP_DB = 20 * np.log10(0.5)   # halving the gain should drop the tone by 6.02 dB
STEP_TOL_DB = 1.0
PAIRS_MIN = 2          # loopback pairs the test expects to find


# ---------------------------------------------------------------- analysis

def blackman_harris(n: int) -> np.ndarray:
    """4-term Blackman-Harris window, periodic form (the right one for an FFT).

    Its sidelobes sit 92 dB down, so a strong tone cannot hide the noise floor, and a
    tone that falls between two bins reads at most 0.83 dB low.
    """
    a0, a1, a2, a3 = 0.35875, 0.48829, 0.14128, 0.01168
    x = 2 * np.pi * np.arange(n) / n
    return a0 - a1 * np.cos(x) + a2 * np.cos(2 * x) - a3 * np.cos(3 * x)


def spectrum(samples: np.ndarray, fs: float = FS, fc: float = FC) -> tuple[np.ndarray, np.ndarray]:
    """Frequency axis in Hz and level of each bin in dBFS.

    0 dBFS is a complex tone of amplitude 1.0 in the samples transfer() returns (it
    scales the 16-bit words by 2**-15). Dividing by the sum of the window makes a tone
    that sits exactly on a bin read its true amplitude.
    """
    x = np.asarray(samples, dtype=complex)
    w = blackman_harris(len(x))
    spec = np.fft.fftshift(np.fft.fft(x * w)) / np.sum(w)
    freqs = fc + np.fft.fftshift(np.fft.fftfreq(len(x), d=1 / fs))
    level = 20 * np.log10(np.maximum(np.abs(spec), 1e-12))
    return freqs, level


@dataclass
class Tone:
    """What one capture says about one expected tone."""
    expect_hz: float
    peak_hz: float      # frequency of the strongest bin within FREQ_TOL_BINS of expect_hz
    level_db: float     # level of that bin, dBFS
    floor_db: float     # median level of the capture away from the tone, dBFS
    error_bins: float   # (peak_hz - expect_hz) / bin width

    @property
    def snr_db(self) -> float:
        return self.level_db - self.floor_db


def measure(samples: np.ndarray, expect_hz: float, fs: float = FS, fc: float = FC) -> Tone:
    """Find the tone near expect_hz and the noise floor around it."""
    freqs, level = spectrum(samples, fs, fc)
    bin_hz = fs / len(level)
    near = np.abs(freqs - expect_hz) <= (FREQ_TOL_BINS + 0.5) * bin_hz
    if not near.any():
        raise ValueError(f"{expect_hz / 1e6:.1f} MHz is outside the captured band "
                         f"{(fc - fs / 2) / 1e6:.1f} to {(fc + fs / 2) / 1e6:.1f} MHz")
    k = np.flatnonzero(near)[np.argmax(level[near])]
    # Leave out the tone and its window skirt (BH4 main lobe is +/-4 bins) for the floor.
    away = np.abs(np.arange(len(level)) - k) > 10
    return Tone(expect_hz=expect_hz, peak_hz=float(freqs[k]), level_db=float(level[k]),
                floor_db=float(np.median(level[away])), error_bins=float((freqs[k] - expect_hz) / bin_hz))


# ---------------------------------------------------------------- the test

@dataclass
class Pair:
    """One transmitter channel and what every receiver channel heard."""
    tx: int
    expect_hz: float
    heard: list[Tone]                 # one per receiver channel, at GAIN
    half: Tone | None = None          # the cabled receiver again, at GAIN / 2
    rx: int | None = None             # receiver channel the tone reached, if any
    settings: str | None = None       # board only: the converter settings that decide the level
    problems: list[str] = field(default_factory=list)

    @property
    def isolation_db(self) -> float | None:
        if self.rx is None or len(self.heard) < 2:
            return None
        others = [t.level_db for j, t in enumerate(self.heard) if j != self.rx]
        return self.heard[self.rx].level_db - max(others)


@dataclass
class Result:
    source: str                       # "board" or "simulated"
    pairs: list[Pair]
    problems: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.problems and all(not p.problems for p in self.pairs)


def judge(pairs: list[Pair], source: str, pairs_min: int = PAIRS_MIN) -> Result:
    """Decide which receiver each transmitter reached, and whether that link is healthy."""
    for p in pairs:
        best = int(np.argmax([t.snr_db for t in p.heard]))
        tone = p.heard[best]
        if tone.snr_db < SNR_MIN_DB:
            continue                  # this DAC is not cabled to any ADC: not an error by itself
        p.rx = best
        if abs(tone.error_bins) > FREQ_TOL_BINS:
            p.problems.append(f"tone at {tone.peak_hz / 1e6:.3f} MHz, expected {p.expect_hz / 1e6:.3f} MHz")
        iso = p.isolation_db
        if iso is not None and iso < ISOLATION_MIN_DB:
            iso_txt = f"{iso:.1f}".replace("-0.0", "0.0")
            p.problems.append(f"only {iso_txt} dB between ADC {best} and the next loudest ADC "
                              f"(need {ISOLATION_MIN_DB:.0f}): a split cable or crosstalk")
        if p.half is None:
            p.problems.append("no half-gain capture")
        else:
            step = p.half.level_db - tone.level_db
            if abs(step - STEP_DB) > STEP_TOL_DB:
                p.problems.append(f"halving the gain moved the tone {step:+.2f} dB, expected "
                                  f"{STEP_DB:+.2f} +/- {STEP_TOL_DB:.1f} dB: the ADC is clipping or the "
                                  "level is not following the gain")
    result = Result(source=source, pairs=pairs)
    linked = [p for p in pairs if p.rx is not None]
    if len(linked) < pairs_min:
        result.problems.append(f"found {len(linked)} loopback pair(s), expected {pairs_min}: check the SMA "
                               "cables go from a DAC port to an ADC port")
    rxs = [p.rx for p in linked]
    if len(set(rxs)) != len(rxs):
        result.problems.append("two DACs reached the same ADC")
    return result


def run(capture, n_tx: int, source: str, n: int = N, gain: float = GAIN,
        pairs_min: int = PAIRS_MIN, fc: float = FC) -> Result:
    """The measurement, independent of where samples come from.

    capture(tx, freq_hz, gain, n) turns on transmitter tx alone at freq_hz and gain,
    and returns a list with one capture of n samples per receiver channel.
    """
    pairs = []
    for tx in range(n_tx):
        f = TONES_HZ[tx % len(TONES_HZ)]
        heard = [measure(x, f, fc=fc) for x in capture(tx, f, gain, n)]
        pair = Pair(tx=tx, expect_hz=f, heard=heard)
        best = int(np.argmax([t.snr_db for t in heard]))
        pair.half = measure(capture(tx, f, gain / 2, n)[best], f, fc=fc)
        pairs.append(pair)
    return judge(pairs, source, pairs_min)


# ---------------------------------------------------------------- sample sources

def check_band(fc: float) -> None:
    """Stop if the overlay does not capture the band this script is written for.

    The ZCU216's base overlay runs at half these rates: its captures are centred on
    614.4 MHz at 1228.8 MSPS, so every frequency printed here would be wrong.
    """
    if abs(fc - FC) > 1e3:
        raise SystemExit(f"this overlay captures around {fc / 1e6:g} MHz, and this script is written for "
                         f"{FC / 1e6:g} MHz (RFSoC 4x2 and ZCU208). For a ZCU216, see S7 module 4.")


def run_board(n: int = N, gain: float = GAIN, pairs_min: int = PAIRS_MIN) -> Result:
    """Measure the real board. Needs the PYNQ image (classic, not PYNQ.remote) and root."""
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    base.init_rf_clks()
    tx_ch = base.radio.transmitter.channel
    rx_ch = base.radio.receiver.channel
    fc = abs(rx_ch[0].adc_block.MixerSettings["Freq"]) * 1e6   # 1228.8 MHz in the base overlay
    check_band(fc)

    def capture(tx: int, freq_hz: float, g: float, count: int) -> list[np.ndarray]:
        for ch in tx_ch:
            ch.control.enable = False
        tx_ch[tx].dac_block.MixerSettings["Freq"] = freq_hz / 1e6
        tx_ch[tx].control.gain = g
        tx_ch[tx].control.enable = True
        rx_ch[0].transfer(count)      # one throwaway capture so the new setting has settled
        return [ch.transfer(count) for ch in rx_ch]

    def settings(p: Pair) -> str:
        dac = tx_ch[p.tx].dac_block
        text = f"DAC current {dac.OutputCurr} uA, mixer scale {dac.MixerSettings['FineMixerScale']}"
        if p.rx is not None:
            text += f", ADC attenuation {rx_ch[p.rx].adc_block.DSA['Attenuation']:.0f} dB"
        return text

    try:
        result = run(capture, len(tx_ch), "board", n, gain, pairs_min, fc)
        for p in result.pairs:
            try:
                p.settings = settings(p)
            except Exception as err:      # never lose a finished measurement over a printout
                p.settings = f"could not be read ({err})"
        return result
    finally:
        for ch in tx_ch:
            ch.control.enable = False


def simulated_capture(cables: dict[int, int | tuple[int, ...]], n_rx: int = 4, link_db: float = -9.0,
                      clip: float = 1.0, freq_error_hz: float = 0.0, seed: int = 1):
    """A stand-in for the board: cables maps a transmitter channel to the receiver
    channel (or tuple of channels) its cable reaches.

    Each cabled tone arrives link_db below the DAC gain, every receiver adds white noise
    60 dB below full scale, the I and Q rails clip at +/-clip, and the samples are
    rounded to 16 bits the way transfer() returns them. freq_error_hz shifts every tone,
    as a mistuned NCO would. Nothing here is a measurement of real hardware.
    """
    rng = np.random.default_rng(seed)
    link = 10 ** (link_db / 20)
    noise = 10 ** (-60 / 20) / np.sqrt(2)

    def capture(tx: int, freq_hz: float, g: float, count: int) -> list[np.ndarray]:
        t = np.arange(count) / FS
        reach = cables.get(tx, ())
        reach = (reach,) if isinstance(reach, int) else tuple(reach)
        out = []
        for rx in range(n_rx):
            x = noise * (rng.standard_normal(count) + 1j * rng.standard_normal(count))
            if rx in reach:
                phase = rng.uniform(0, 2 * np.pi)
                x = x + g * link * np.exp(2j * np.pi * (freq_hz + freq_error_hz - FC) * t + 1j * phase)
            x = np.clip(x.real, -clip, clip) + 1j * np.clip(x.imag, -clip, clip)
            out.append(np.round(x * 2 ** 15) / 2 ** 15)
        return out

    return capture


def run_simulated(cables: dict[int, int | tuple[int, ...]] | None = None, n: int = N, gain: float = GAIN,
                  **kw) -> Result:
    cables = {0: 2, 1: 3} if cables is None else cables      # the 4x2 notebook's loopback
    return run(simulated_capture(cables, **kw), n_tx=2, source="simulated", n=n, gain=gain)


# ---------------------------------------------------------------- report

def report(result: Result, n: int = N) -> str:
    lines = []
    if result.source == "simulated":
        lines.append("SIMULATED CAPTURES: no board was used. This checks the analysis, not your hardware.")
    lines.append(f"S4 smoke test  N {n}  FS {FS / 1e6:.1f} MSPS complex  CENTRE {FC / 1e6:.1f} MHz  "
                 f"BIN {FS / n / 1e6:.3f} MHz")
    for p in result.pairs:
        lines.append(f"DAC channel {p.tx}: {p.expect_hz / 1e6:.1f} MHz")
        if p.settings:
            lines.append(f"  settings: {p.settings}")
        for j, t in enumerate(p.heard):
            mark = "  <- cabled" if j == p.rx else ""
            lines.append(f"  ADC channel {j}  {t.level_db:7.1f} dBFS at {t.peak_hz / 1e6:9.3f} MHz  "
                         f"SNR {t.snr_db:5.1f} dB{mark}")
        if p.rx is None:
            lines.append("  no ADC heard this DAC (not cabled)")
        else:
            lines.append(f"  isolation {p.isolation_db:.1f} dB  half-gain step "
                         f"{p.half.level_db - p.heard[p.rx].level_db:+.2f} dB")
        lines += [f"  problem: {msg}" for msg in p.problems]
    lines += [f"problem: {msg}" for msg in result.problems]
    links = ", ".join(f"DAC {p.tx} -> ADC {p.rx}" for p in result.pairs if p.rx is not None) or "none"
    lines.append(("PASS" if result.passed else "FAIL") + f": loopback pairs {links}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--board", action="store_true", help="measure the board this runs on")
    where.add_argument("--simulate", action="store_true", help="run the checks on simulated captures")
    ap.add_argument("-n", type=int, default=N, help=f"samples per capture (default {N}; above 16384 a capture can lose samples)")
    ap.add_argument("--pairs", type=int, default=PAIRS_MIN, help=f"loopback pairs expected (default {PAIRS_MIN})")
    args = ap.parse_args(argv)
    if not 16 <= args.n <= 32768:
        ap.error("transfer() accepts 16 to 32768 samples")
    result = run_board(args.n, pairs_min=args.pairs) if args.board else run_simulated(n=args.n)
    print(report(result, args.n))
    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.exit(main())
