# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""RF sampling helpers shared by the F5 labs: folding, a model RF-ADC, and spectrum measurements.

Frequencies are in MHz and sample rates in MSPS, so a time step is in microseconds.
Levels are in dBFS, where 0 dBFS is a sine wave that just reaches full scale.
Needs NumPy only.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

FS = 4915.2                 # the sample rate the RFSoC 4x2 and ZCU208 labs use, MSPS


# ------------------------------------------------------------------ decibels
def db(power_ratio):
    """A power ratio in dB."""
    return 10 * np.log10(np.maximum(power_ratio, 1e-300))


def undb(level_db):
    """A level in dB as a power ratio."""
    return 10 ** (np.asarray(level_db, dtype=float) / 10)


def power_sum(*levels_db):
    """Add powers that are given in dB, such as noise from two sources that do not know each other."""
    return float(db(sum(undb(x) for x in levels_db)))


# ------------------------------------------------------------------ folding
def zone(f: float, fs: float = FS) -> int:
    """The Nyquist zone a real frequency is in: 1 is 0 to fs/2, 2 is fs/2 to fs, and so on."""
    return int(abs(f) // (fs / 2)) + 1


def fold(f: float, fs: float = FS) -> float:
    """Where a real signal at f appears after sampling at fs: its distance to the nearest multiple of fs."""
    return abs(f - fs * round(f / fs))


def flipped(f: float, fs: float = FS) -> bool:
    """True in even zones, where the folded band arrives mirrored."""
    return zone(f, fs) % 2 == 0


def on_bin(f: float, fs: float, n: int) -> float:
    """The frequency nearest f that fits a whole, odd number of cycles into n samples."""
    k = int(round(f * n / fs))
    return (k if k % 2 else k + 1) * fs / n


# ------------------------------------------------------------------ a model RF-ADC
@dataclass
class Adc:
    """A behavioural RF-ADC: clock jitter, sub-ADC mismatch, distortion, noise, clipping, rounding.

    The defaults are an ideal converter with infinite resolution. Full scale is amplitude 1.0."""
    fs: float = FS
    bits: int | None = None             # None: no rounding
    nsd: float | None = None            # its own noise, dBFS/Hz
    jitter_fs: float = 0.0              # rms, femtoseconds
    hd2: float | None = None            # dBc, for a full-scale sine
    hd3: float | None = None            # dBc, for a full-scale sine
    offsets: np.ndarray | None = None   # one per sub-ADC, fraction of full scale
    gains: np.ndarray | None = None     # one per sub-ADC, such as 1.0002
    skews_fs: np.ndarray | None = None  # one per sub-ADC, femtoseconds
    ref_spur: tuple[float, float] | None = None     # the clock's reference spur: (offset MHz, dBc at 1 GHz)
    seed: int = 1

    def sample(self, tones, n: int) -> np.ndarray:
        """Sample a sum of sines. `tones` is a list of (MHz, dBFS) or (MHz, dBFS, phase in radians)."""
        rng = np.random.default_rng(self.seed)
        t = np.arange(n) / self.fs                          # microseconds
        if self.jitter_fs:
            t = t + self.jitter_fs * 1e-9 * rng.standard_normal(n)
        if self.skews_fs is not None:
            t = t + np.resize(np.asarray(self.skews_fs, float), n) * 1e-9
        if self.ref_spur:                                   # a clock edge that sways to and fro, steadily
            offset, dbc = self.ref_spur
            sway = 2 * 10 ** (dbc / 20) / (2 * np.pi * 1000)        # microseconds: two sidebands at 1 GHz
            t = t + sway * np.sin(2 * np.pi * offset * t)
        x = np.zeros(n)
        for tone in tones:
            f, level = tone[0], tone[1]
            phase = tone[2] if len(tone) > 2 else 0.7
            x += 10 ** (level / 20) * np.sin(2 * np.pi * f * t + phase)
        if self.hd2 is not None:                            # a sine A through a2 x^2 makes a2 A^2 / 2 at 2f
            x = x + 2 * 10 ** (self.hd2 / 20) * (x**2 - np.mean(x**2))
        if self.hd3 is not None:                            # and a3 x^3 makes a3 A^3 / 4 at 3f
            x = x + 4 * 10 ** (self.hd3 / 20) * x**3
        if self.gains is not None:
            x = x * np.resize(np.asarray(self.gains, float), n)
        if self.offsets is not None:
            x = x + np.resize(np.asarray(self.offsets, float), n)
        if self.nsd is not None:
            x = x + noise_rms(self.nsd, self.fs) * rng.standard_normal(n)
        x = np.clip(x, -1.0, 1.0)
        if self.bits is not None:
            lsb = 2.0 ** (1 - self.bits)
            x = np.clip(np.round(x / lsb), -(2 ** (self.bits - 1)), 2 ** (self.bits - 1) - 1) * lsb
        return x


def noise_rms(nsd: float, fs: float = FS) -> float:
    """RMS voltage, as a fraction of full scale, of white noise of `nsd` dBFS/Hz over 0 to fs/2.

    0 dBFS is a full-scale sine, whose RMS value is 1/sqrt(2)."""
    total = nsd + 10 * np.log10(fs * 1e6 / 2)               # dBFS over the first Nyquist zone
    return float(10 ** (total / 20) / np.sqrt(2))


# ------------------------------------------------------------------ measuring
def blackman_harris(n: int) -> np.ndarray:
    a = (0.35875, 0.48829, 0.14128, 0.01168)
    x = 2 * np.pi * np.arange(n) / n
    return a[0] - a[1] * np.cos(x) + a[2] * np.cos(2 * x) - a[3] * np.cos(3 * x)


ENBW = 2.0044               # noise bandwidth of that window, in bins
LOBE = 5                    # bins either side of a line that belong to it


def spectrum(x: np.ndarray, averages: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Power in each bin of a real capture, 0 to fs/2, as a ratio to a full-scale sine.

    A sine on a bin reads its own level. Returns (bin numbers over n, power). Power spectra of
    `averages` equal pieces are averaged."""
    n = len(x) // averages
    w = blackman_harris(n)
    p = np.zeros(n // 2 + 1)
    for i in range(averages):
        p += np.abs(np.fft.rfft(x[i * n:(i + 1) * n] * w) / (w.sum() / 2)) ** 2
    return np.arange(n // 2 + 1) / n, p / averages


@dataclass
class Result:
    fs: float
    n: int
    tone_mhz: float
    tone_dbfs: float
    noise_dbfs: float                                       # everything but the tone, its harmonics and DC
    nsd: float                                              # dBFS/Hz, with the other lines left out as well
    harmonics: dict[int, tuple[float, float]] = field(default_factory=dict)   # order: (MHz, dBc)
    worst: tuple[float, float] = (0.0, -300.0)              # biggest other line, harmonics included
    worst_not_harmonic: tuple[float, float] = (0.0, -300.0)

    @property
    def snr(self) -> float:
        return self.tone_dbfs - self.noise_dbfs

    @property
    def thd(self) -> float:
        return power_sum(*(lv for _, lv in self.harmonics.values()))

    @property
    def sinad(self) -> float:
        return -power_sum(-self.snr, self.thd)

    @property
    def enob(self) -> float:
        return (self.sinad - 1.76) / 6.02


def line_level(p: np.ndarray, k: int) -> float:
    """Power of the line at bin k, in dBFS, from every bin of its lobe."""
    return float(db(p[max(k - LOBE, 0):k + LOBE + 1].sum() / ENBW))


def measure(x: np.ndarray, tone_mhz: float, fs: float = FS, orders=(2, 3, 4, 5)) -> Result:
    """SNR, harmonics, SFDR, SINAD, ENOB and NSD of one tone, over the whole first Nyquist zone.

    `tone_mhz` is the true input frequency, in any zone."""
    n = len(x)
    _, p = spectrum(x)
    used = np.zeros(len(p), dtype=bool)
    used[:LOBE + 1] = True                                  # the window's view of any DC offset

    def claim(f):
        k = int(round(fold(f, fs) * n / fs))
        idx = np.arange(max(k - LOBE, 0), min(k + LOBE + 1, len(p)))
        fresh = not used[idx].any()
        used[idx] = True
        return k, fresh

    k0, _ = claim(tone_mhz)
    tone = line_level(p, k0)
    harmonics = {}
    for m in orders:
        k, fresh = claim(m * tone_mhz)
        if fresh:                                           # a harmonic under the tone cannot be measured
            harmonics[m] = (fold(m * tone_mhz, fs), line_level(p, k) - tone)
    # As IEEE 1241 defines it, SNR leaves out the harmonics but not the other lines.
    noise = float(db(p[~used].sum() / ENBW))
    # Other lines: well above the typical noise bin. The noise density leaves them out too.
    rest = np.where(used, 0.0, p)
    floor = np.median(rest[rest > 0]) / np.log(2)           # the mean of noise power from its median
    worst_other = (0.0, -300.0)
    for k in np.argsort(rest)[::-1]:
        if rest[k] < 16 * floor:
            break
        if not used[k]:
            lobe = p[max(k - LOBE, 0):k + LOBE + 1] * ~used[max(k - LOBE, 0):k + LOBE + 1]
            level = float(db(lobe.sum() / ENBW)) - tone     # leave out bins that belong to another line
            if level > worst_other[1]:
                worst_other = (k * fs / n, level)
            used[max(k - LOBE, 0):k + LOBE + 1] = True
    nsd = float(db(p[~used].mean() * len(p) / ENBW)) - 10 * np.log10(fs * 1e6 / 2)
    candidates = [worst_other, *harmonics.values()]
    return Result(fs, n, k0 * fs / n, tone, noise, float(nsd), harmonics,
                  max(candidates, key=lambda c: c[1]), worst_other)
