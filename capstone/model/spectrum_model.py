#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model of the Tier 1 capstone: every bit of the spectrum analyzer, in NumPy.

    samples Q1.15 -> Hann window Q0.16 -> N-point FFT, halved and rounded at each stage,
    24-bit Q2.22 -> |X|^2, 48 bits -> average of 2^k frames, 64-bit Q48.16

This file is the definition. An implementation in RTL, HLS, CASPER or a generated core is
right when it returns these integers, bit for bit.

    python3 spectrum_model.py                       a simulated 1300 MHz tone, as the core sees it
    python3 spectrum_model.py --rf 1310 --amp 0.5 --avg-log2 8
    python3 spectrum_model.py --avg-log2 1 --vectors build/vectors      test vectors, as text

Frequencies in MHz. Needs NumPy.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- the instrument
NFFT = 4096
FS = 307.2                  # complex samples per microsecond: 4915.2 MSPS decimated by 16
NCO = 1228.8                # the RF frequency at the centre of the band (bin 0)
PASSBAND = 0.8 * FS / 2     # 122.88 MHz either side of the NCO: the decimation filters' passband

# ------------------------------------------------------------------ the formats
SAMPLE_FRAC = 15            # input: 16-bit signed, Q1.15
WINDOW_FRAC = 16            # window: 16-bit unsigned, Q0.16
DATA_FRAC = 22              # FFT data: 24-bit signed, Q2.22
DATA_BITS = 24
TWIDDLE_FRAC = 16           # twiddles: 18-bit signed, Q2.16, so 1.0 is exactly 65536
POWER_FRAC = 2 * DATA_FRAC  # power: 48-bit unsigned
AVG_FRAC = 16               # average: 64-bit unsigned, Q48.16, in units of the power's last bit
AVG_LOG2_MAX = 16


def round_even_shift(v: np.ndarray, shift: int) -> np.ndarray:
    """v / 2**shift, rounded to the nearest integer, and to the even one when v is halfway."""
    half = np.int64(1) << np.int64(shift - 1)
    plus_half = v + half
    tie = (plus_half & ((half << np.int64(1)) - 1)) == 0
    return (plus_half >> np.int64(shift)) & ~tie.astype(np.int64)


def round_half_up(x: np.ndarray) -> np.ndarray:
    """Nearest integer to a real number. Used for the tables, where no value is halfway."""
    return np.where(x >= 0, np.floor(x + 0.5), -np.floor(-x + 0.5)).astype(np.int64)


# ------------------------------------------------------------------- the tables
def hann(n: int = NFFT) -> np.ndarray:
    """Periodic Hann window, Q0.16. Values that would round to 1.0 are held at 65535."""
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n)
    return np.minimum(round_half_up(65536 * w), 65535)


def twiddles(block: int) -> tuple[np.ndarray, np.ndarray]:
    """exp(-j 2 pi k / block) for k = 0 to block/2 - 1, real and imaginary parts, Q2.16."""
    angle = 2 * np.pi * np.arange(block // 2) / block
    return round_half_up(65536 * np.cos(angle)), round_half_up(65536 * -np.sin(angle))


def bit_reverse(n: int) -> np.ndarray:
    """bit_reverse(n)[m] is m with its log2(n) bits in the opposite order."""
    idx, out = np.arange(n), np.zeros(n, dtype=np.int64)
    for _ in range(n.bit_length() - 1):
        out = (out << 1) | (idx & 1)
        idx = idx >> 1
    return out


# -------------------------------------------------------------------- the chain
def apply_window(i: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Frames of samples (..., N) as integers -> windowed Q2.22. 15 + 16 fraction bits, less 9."""
    w = hann(i.shape[-1])
    shift = SAMPLE_FRAC + WINDOW_FRAC - DATA_FRAC
    return (round_even_shift(np.asarray(i, np.int64) * w, shift),
            round_even_shift(np.asarray(q, np.int64) * w, shift))


def fft_fixed(re: np.ndarray, im: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """DFT / N of the last axis, radix-2 decimation in frequency, natural order out.

    Each stage splits every block of L into halves a and b and replaces them with
        (a + b) / 2   and   (a - b) / 2 * W_L^k
    each rounded once, half to even, from the full-length product."""
    n = re.shape[-1]
    lead = re.shape[:-1]
    block = n
    while block >= 2:
        half = block // 2
        re, im = re.reshape(*lead, -1, block), im.reshape(*lead, -1, block)
        ar, ai, br, bi = re[..., :half], im[..., :half], re[..., half:], im[..., half:]
        wr, wi = twiddles(block)
        dr, di = ar - br, ai - bi
        re = np.concatenate([round_even_shift(ar + br, 1),
                             round_even_shift(dr * wr - di * wi, 1 + TWIDDLE_FRAC)], axis=-1)
        im = np.concatenate([round_even_shift(ai + bi, 1),
                             round_even_shift(dr * wi + di * wr, 1 + TWIDDLE_FRAC)], axis=-1)
        block = half
    re, im = re.reshape(*lead, n), im.reshape(*lead, n)
    order = bit_reverse(n)
    return re[..., order], im[..., order]


def power(re: np.ndarray, im: np.ndarray) -> np.ndarray:
    """re^2 + im^2, exact. Below 2^47, so it fits 48 bits, and int64."""
    return re * re + im * im


def average(p: np.ndarray, avg_log2: int) -> np.ndarray:
    """Mean of 2^k frames of power (2^k, N) in Q48.16, as uint64. Exact: nothing is dropped."""
    if p.shape[0] != 1 << avg_log2:
        raise ValueError(f"{p.shape[0]} frames, expected 2^{avg_log2}")
    shifted = p.astype(np.uint64) << np.uint64(AVG_FRAC - avg_log2)
    return shifted.sum(axis=0, dtype=np.uint64)


def measure(i: np.ndarray, q: np.ndarray, avg_log2: int = 0, n: int = NFFT) -> np.ndarray:
    """What the power window holds after one run on the first n * 2^avg_log2 samples."""
    frames = 1 << avg_log2
    need = frames * n
    if len(i) < need or len(q) < need:
        raise ValueError(f"needs {need} samples, got {min(len(i), len(q))}")
    total = np.zeros(n, dtype=np.uint64)
    chunk = max(1, (1 << 20) // n)                      # about a million samples at a time
    for f in range(0, frames, chunk):
        part = slice(f * n, min(f + chunk, frames) * n)
        x = [np.asarray(v[part], np.int64).reshape(-1, n) for v in (i, q)]
        p = power(*fft_fixed(*apply_window(*x)))
        total += (p.astype(np.uint64) << np.uint64(AVG_FRAC - avg_log2)).sum(axis=0, dtype=np.uint64)
    return total


def peak_bin(avg: np.ndarray) -> int:
    """PEAK_BIN: the bin with the most power, the lowest one if there is a tie."""
    return int(np.argmax(avg))


# ------------------------------------------- from register words to an RF spectrum
def coherent_gain(n: int = NFFT) -> float:
    """What the window does to a tone that sits exactly on a bin: the mean of w, just under 0.5."""
    return float(hann(n).sum()) / 2**WINDOW_FRAC / n


def enbw_bins(n: int = NFFT) -> float:
    """The window's noise bandwidth in bins: 1.5 for a Hann window."""
    w = hann(n).astype(float)
    return float(n * (w**2).sum() / w.sum() ** 2)


def to_dbfs(avg: np.ndarray, n: int | None = None) -> np.ndarray:
    """Averaged power words -> dBFS, same order. A complex tone of amplitude 1.0 on a bin reads
    0 dBFS, the convention of the 101 labs. A word of 0 reads -inf."""
    n = n or len(avg)
    full_scale = (2.0**DATA_FRAC * coherent_gain(n)) ** 2 * 2.0**AVG_FRAC
    with np.errstate(divide="ignore"):
        return 10 * np.log10(np.asarray(avg, dtype=float) / full_scale)


def bin_to_mhz(k, n: int = NFFT, fs: float = FS, nco: float = NCO):
    """RF frequency of FFT bin k: bins above n/2 are the ones below the NCO."""
    k = np.asarray(k)
    return nco + np.where(k < n // 2, k, k - n) * (fs / n)


def mhz_to_bin(f: float, n: int = NFFT, fs: float = FS, nco: float = NCO) -> int:
    """The FFT bin nearest to an RF frequency."""
    return int(np.round((f - nco) * n / fs)) % n


@dataclass
class Spectrum:
    """A spectrum in display order: lowest frequency first."""
    mhz: np.ndarray
    dbfs: np.ndarray
    fs: float
    nco: float

    @property
    def rbw_khz(self) -> float:
        return enbw_bins(len(self.mhz)) * self.fs / len(self.mhz) * 1000

    @property
    def passband(self) -> np.ndarray:
        """True for the bins inside the decimation filters' passband."""
        return np.abs(self.mhz - self.nco) <= 0.8 * self.fs / 2

    def peak(self) -> tuple[float, float]:
        k = int(np.argmax(self.dbfs))
        return float(self.mhz[k]), float(self.dbfs[k])


def spectrum(avg: np.ndarray, fs: float = FS, nco: float = NCO) -> Spectrum:
    """Power words, bin 0 first -> a frequency axis and levels, ready to plot."""
    n = len(avg)
    order = np.fft.fftshift(np.arange(n))
    return Spectrum(bin_to_mhz(order, n, fs, nco), to_dbfs(avg)[order], fs, nco)


# ------------------------------------------------------------- simulated samples
def simulate(tones: list[tuple[float, float]], count: int, noise_dbfs: float | None = -69.0,
             fs: float = FS, nco: float = NCO, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """I and Q as the RF-ADC tile would deliver them: tones (MHz, amplitude) and white noise with
    `noise_dbfs` of total power in the 307.2 MHz span, rounded to 16-bit words.

    -69 dBFS is the 101 labs' simulated noise, -60 dBFS over 2457.6 MHz, seen through a span
    one eighth as wide. It is a made-up level, not a measurement of a converter: AMD's data sheet
    figure of -154 dBFS/Hz comes to about -75 dBFS here."""
    rng = np.random.default_rng(seed)
    t = np.arange(count) / fs
    x = np.zeros(count, dtype=complex)
    for f, amp in tones:
        x += amp * np.exp(2j * np.pi * ((f - nco) * t + rng.random()))
    if noise_dbfs is not None:
        sigma = np.sqrt(10 ** (noise_dbfs / 10) / 2)
        x += sigma * (rng.standard_normal(count) + 1j * rng.standard_normal(count))

    def word(v):
        return np.clip(np.round(v * 2**15), -2**15, 2**15 - 1).astype(np.int64)
    return word(x.real), word(x.imag)


def write_vectors(folder, i: np.ndarray, q: np.ndarray, avg_log2: int, n: int = NFFT) -> Path:
    """Test vectors as plain decimal text, for a testbench in any language.

    samples.txt    one sample per line, `I Q`, 16-bit signed
    fft.txt        the first frame after the FFT, `re im` for each bin in natural order, 24-bit signed
    power.txt      one averaged power per line, bin 0 first, 64-bit unsigned"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    count = n << avg_log2
    i, q = np.asarray(i[:count], np.int64), np.asarray(q[:count], np.int64)
    re, im = fft_fixed(*apply_window(i[:n], q[:n]))
    np.savetxt(folder / "samples.txt", np.column_stack([i, q]), fmt="%d")
    np.savetxt(folder / "fft.txt", np.column_stack([re, im]), fmt="%d")
    (folder / "power.txt").write_text("".join(f"{int(p)}\n" for p in measure(i, q, avg_log2, n)), encoding="ascii")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rf", type=float, default=1300.0, help="tone frequency, MHz (default 1300)")
    ap.add_argument("--amp", type=float, default=0.25, help="tone amplitude, 1.0 is full scale (default 0.25)")
    ap.add_argument("--avg-log2", type=int, default=4, help="average 2^k frames (default 4)")
    ap.add_argument("--nco", type=float, default=NCO, help="centre frequency, MHz (default 1228.8)")
    ap.add_argument("--vectors", type=Path, metavar="FOLDER", help="also write samples.txt, fft.txt and power.txt")
    args = ap.parse_args(argv)
    i, q = simulate([(args.rf, args.amp)], NFFT << args.avg_log2, nco=args.nco)
    if args.vectors:
        write_vectors(args.vectors, i, q, args.avg_log2)
    avg = measure(i, q, args.avg_log2)
    s = spectrum(avg, nco=args.nco)
    f, level = s.peak()
    away = s.passband & (np.abs(s.mhz - f) > 5.0)
    floor = 10 * np.log10(np.mean(10 ** (s.dbfs[away] / 10)))
    print(f"simulated: {NFFT} bins of {FS / NFFT * 1000:.1f} kHz, RBW {s.rbw_khz:.1f} kHz, "
          f"{1 << args.avg_log2} frames in {(NFFT << args.avg_log2) / FS:.2f} us")
    print(f"peak bin {peak_bin(avg)}: {f:.3f} MHz, {level:.2f} dBFS; floor {floor:.1f} dBFS per bin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
