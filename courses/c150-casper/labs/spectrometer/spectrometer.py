#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""CASPER's tutorial spectrometer for the RFSoC 4x2, twice: a fixed-point model of what the logic
does, and the host code that sets it up, reads it and turns it into dBFS and MHz. The host code is
the same for both, so you can practise on the model and then point it at a board.

    python3 spectrometer.py                         the complex design, on the model
    python3 spectrometer.py --design real           the real design
    python3 spectrometer.py --no-noise              only the arithmetic's own noise
    python3 spectrometer.py --acc-frac 46           an accumulator that keeps every bit
    python3 spectrometer.py --board 192.168.2.140   the real thing (casperfpga, CASPER's .fpg)

The bit widths, tap counts and register names come from CASPER's models
rfsoc4x2_tut_spec_cx.slx and rfsoc4x2_tut_spec.slx. The model rounds where CASPER's blocks round,
but it is not their code: expect the same levels, not the same last bits. Needs NumPy.

0 dBFS is a complex tone of amplitude 1.0 on a channel's centre, as in the 101 labs. A sine that
just fills the ADC reads -6 dBFS: half of a real sine is at the negative frequency.
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, replace

import numpy as np

NSD = -154.0            # the ADC's noise, dB below a full-scale sine, per Hz (AMD DS926, typical)


@dataclass(frozen=True)
class Design:
    name: str
    fs_adc: float           # MSPS
    decimation: int
    is_complex: bool
    nfft: int               # transform length
    lanes: int              # channels that leave the FFT on each clock, one shared BRAM for each
    clock: float            # MHz
    data_bits: int          # PFB output, FFT data
    pfb_coeff_bits: int
    fft_coeff_bits: int = 18
    taps: int = 4
    bin_width: float = 1.0  # the PFB's "bin width scaling"
    ties: str = "even"      # how the FFT rounds a half: "even", or "away" from zero ("+/- Inf")
    acc_bits: int = 64
    acc_frac: int = 34      # fraction bits the accumulator keeps
    nco: float = 0.0        # MHz at the centre of a complex band

    @property
    def fs(self) -> float:
        """Sample rate into the filter bank, MSPS."""
        return self.fs_adc / self.decimation

    @property
    def channels(self) -> int:
        return self.nfft if self.is_complex else self.nfft // 2

    @property
    def spacing(self) -> float:
        """Channel spacing in MHz."""
        return self.fs / self.nfft

    @property
    def data_frac(self) -> int:
        return self.data_bits - 1

    @property
    def dropped_bits(self) -> int:
        """Bits of |X|^2 that the accumulator does not keep."""
        return 2 * self.data_frac - self.acc_frac


COMPLEX = Design("cx", 3932.16, 2, True, 2048, 8, 245.76, data_bits=24, pfb_coeff_bits=24, nco=983.04)
REAL = Design("real", 3932.16, 2, False, 4096, 4, 245.76, data_bits=18, pfb_coeff_bits=16, ties="away")
DESIGNS = {"cx": COMPLEX, "real": REAL}


# -------------------------------------------------------------------------- the logic
def pfb_taps(d: Design) -> np.ndarray:
    """The filter's coefficients: a sinc times a Hamming window, CASPER's formula."""
    n = np.arange(0.5, d.taps * d.nfft)
    return np.hamming(len(n)) * np.sinc(d.bin_width * (n / d.nfft - d.taps / 2))


def pfb_growth(d: Design) -> int:
    """Bits the sum over the taps can grow. CASPER's block divides its output by 2^growth."""
    worst = np.abs(pfb_taps(d)).reshape(d.taps, d.nfft).sum(axis=0).max()
    return max(0, int(np.ceil(np.log2(worst))))


def channel_gain(d: Design) -> float:
    """What a tone of amplitude 1.0 on a channel's centre becomes at the FFT's output."""
    return float(pfb_taps(d).sum()) / d.nfft / 2 ** pfb_growth(d)


def noise_bandwidth(d: Design) -> float:
    """Equivalent noise bandwidth of a channel, in channels."""
    h = pfb_taps(d)
    return float(d.nfft * (h**2).sum() / h.sum() ** 2)


def response_db(d: Design, offset) -> np.ndarray:
    """Level of a tone that is `offset` channels away from a channel's centre, in dB."""
    h, n = pfb_taps(d), np.arange(d.taps * d.nfft)
    off = np.atleast_1d(np.asarray(offset, float))
    r = np.array([abs(np.sum(h * np.exp(-2j * np.pi * o * n / d.nfft))) for o in off]) / h.sum()
    return 20 * np.log10(np.maximum(r, 1e-12))


def _pfb(d: Design, x: np.ndarray) -> np.ndarray:
    """16-bit integer samples -> one filtered frame per spectrum, in units of the data's last bit."""
    q = 2.0 ** (d.pfb_coeff_bits - 1)
    h = (np.round(pfb_taps(d) * q) / q).reshape(d.taps, d.nfft)
    frames = x.reshape(-1, d.nfft)
    total = sum(h[t] * frames[t:len(frames) - d.taps + 1 + t] for t in range(d.taps))
    return np.round(total * 2.0 ** (d.data_frac - 15 - pfb_growth(d)))


def _round(z: np.ndarray, ties: str) -> np.ndarray:
    if ties == "even":
        return np.round(z.real) + 1j * np.round(z.imag)
    return (np.copysign(np.floor(np.abs(z.real) + 0.5), z.real)
            + 1j * np.copysign(np.floor(np.abs(z.imag) + 0.5), z.imag))


def _bit_reverse(n: int) -> np.ndarray:
    k, out = np.arange(n), np.zeros(n, dtype=int)
    for _ in range(n.bit_length() - 1):
        out, k = (out << 1) | (k & 1), k >> 1
    return out


def fft(d: Design, x: np.ndarray, shift: int = -1) -> tuple[np.ndarray, bool]:
    """Radix-2 FFT of integer frames. Each stage rounds twice, as CASPER's butterflies do: the
    twiddle product, and the halved sum. Bit s of `shift` halves stage s; -1 halves them all.
    Returns (X, overflow). A value that does not fit wraps around, like CASPER's default."""
    n, full = x.shape[-1], 2.0 ** d.data_frac
    q = 2.0 ** (d.fft_coeff_bits - 1)
    y = np.asarray(x, complex)[..., _bit_reverse(n)]
    overflow, half, stage = False, 1, 0
    while half < n:
        w = np.exp(-1j * np.pi * np.arange(half) / half)
        w = np.minimum(np.round(w.real * q), q - 1) / q + 1j * np.round(w.imag * q) / q
        y = y.reshape(*y.shape[:-1], -1, 2 * half) if y.shape[-1] != 2 * half else y
        a, b = y[..., :half], _round(y[..., half:] * w, d.ties)
        y = np.concatenate([a + b, a - b], axis=-1)
        if (shift >> stage) & 1:
            y = _round(y / 2, d.ties)
        big = np.maximum(np.abs(y.real), np.abs(y.imag)) >= full
        if big.any():
            overflow = True
            y = ((y.real + full) % (2 * full) - full) + 1j * ((y.imag + full) % (2 * full) - full)
        y = y.reshape(*x.shape[:-1], n)
        half, stage = 2 * half, stage + 1
    return y, overflow


def spectra(d: Design, x: np.ndarray, shift: int = -1) -> tuple[np.ndarray, bool]:
    """Samples -> |X|^2 of each spectrum, exact integers in units of 2^-(2 * data_frac)."""
    parts = (x.real, x.imag) if d.is_complex else (x, np.zeros_like(x))
    f = _pfb(d, parts[0]) + 1j * (_pfb(d, parts[1]) if d.is_complex else 0)
    y, overflow = fft(d, f, shift)
    y = y[:, :d.channels]
    re, im = y.real.astype(np.int64), y.imag.astype(np.int64)
    return re * re + im * im, overflow


def accumulate(d: Design, power: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
    """Add spectra the way simple_bram_vacc does: every addition cuts off the bits that the sum has
    no room for, and a sum that gets too large wraps around."""
    p = power.astype(np.uint64)
    cut = d.dropped_bits
    p = p >> np.uint64(cut) if cut >= 0 else p << np.uint64(-cut)
    total = p.sum(axis=0, dtype=np.uint64)
    if start is not None:
        total = total + start
    return total & np.uint64(2**d.acc_bits - 1)


# ------------------------------------------------------------------- simulated samples
def simulate(d: Design, count: int, tones=(), nsd: float | None = NSD, seed: int = 1,
             offset_spurs_dbfs: float | None = -92.0) -> np.ndarray:
    """What the RFDC hands to the filter bank: 16-bit integers, real or complex.

    tones: (MHz at the input, amplitude as a fraction of the ADC's full scale). nsd: noise in dB
    below a full-scale sine per Hz, or None. offset_spurs_dbfs: lines at multiples of fs/8, from
    the small offsets between the slow converters inside the ADC. The decimation filter's roll-off
    at the edges of the band is not in here."""
    rng = np.random.default_rng(seed)
    t = np.arange(count) / d.fs
    lines = [(f, a / 2) for f, a in tones]
    if offset_spurs_dbfs is not None:
        lines += [(k * d.fs_adc / 8, 10 ** (offset_spurs_dbfs / 20)) for k in range(0, 4)]
    x = np.zeros(count, complex)
    for f, a in lines:
        x += a * np.exp(2j * np.pi * ((f - d.nco) * t + rng.random()))
    density = None if nsd is None else 0.5 * 10 ** (nsd / 10) * 1e6     # of a real signal, per MHz

    def word(v):
        return np.clip(np.round(v * 2**15), -2**15, 2**15 - 1)

    if not d.is_complex:
        y = 2 * x.real                                  # a real line: both halves
        if density is not None:
            y = y + np.sqrt(density * d.fs / 2) * rng.standard_normal(count)
        return word(y)
    if density is not None:
        # The mixer keeps one half of the real spectrum, and half the power of each line in it.
        sigma = np.sqrt(density / 2 * d.fs / 2)
        x += sigma * (rng.standard_normal(count) + 1j * rng.standard_normal(count))
    return word(x.real) + 1j * word(x.imag)


# ------------------------------------------------- the same registers, without a board
class SimFpga:
    """Answers the few casperfpga calls that the host code makes. Time passes when somebody looks at
    acc_cnt: three accumulations finish after a reset, and then it stands still, because making one
    takes this model far longer than a board. `torn=True` finishes one more during a readout."""

    def __init__(self, d: Design, torn: bool = False, **signal):
        self.d, self.torn, self.signal = d, torn, signal
        self.reg = {"acc_len": 0, "adc_chan_sel": 0, "cnt_rst": 0, "acc_cnt": 0, "sync_cnt": 0}
        self.words = np.zeros(d.channels, dtype=np.uint64)
        self.reads = self.to_come = self.fills = 0

    def write_int(self, name: str, value: int) -> None:
        if name not in self.reg or name.endswith("_cnt"):
            raise KeyError(name)
        if name == "cnt_rst" and self.reg[name] == 1 and value == 0:
            self.reg["acc_cnt"], self.reg["sync_cnt"], self.to_come = 0, 1, 3
        self.reg[name] = int(value)

    def read_uint(self, name: str) -> int:
        value = self.reg[name]
        if name == "acc_cnt" and self.to_come:
            self.to_come -= 1
            self.reg["acc_cnt"] += 1
            if self.to_come == 0:
                self._fill()
        return value

    def read(self, name: str, size: int, offset: int = 0) -> bytes:
        if self.torn and self.reads == self.d.lanes // 2:
            self._fill()
            self.reg["acc_cnt"] += 1
        self.reads += 1
        lane = self.words[int(name[1:]) - 1::self.d.lanes]
        return lane.astype(">u8").tobytes()[offset:offset + size]

    def _fill(self) -> None:
        d, left, total, k = self.d, self.reg["acc_len"], None, 0
        base = self.signal.get("seed", 1) + 1000 * self.fills
        while left > 0:                                 # a few spectra at a time
            n = min(left, 128)
            x = simulate(d, (n + d.taps - 1) * d.nfft, **{**self.signal, "seed": base + k})
            total = accumulate(d, spectra(d, x)[0], total)
            left, k = left - n, k + 1
        self.words, self.fills = total, self.fills + 1


# ------------------------------------------------------------------------ the host side
class Spectrometer:
    """Set up and read either design. `fpga` is a casperfpga.CasperFpga, or the SimFpga above."""

    def __init__(self, fpga, d: Design):
        self.fpga, self.d, self.acc_len = fpga, d, 0

    def spectrum_time(self) -> float:
        """Seconds between spectra: a transform's worth of samples, all used once."""
        return self.d.nfft / self.d.fs * 1e-6

    def start(self, acc_len: int, adc: int = 3) -> None:
        """adc: 0 is ADC_D, 1 is ADC_C, 2 is ADC_B, 3 is ADC_A."""
        if not 0 < acc_len < 2**32 // (self.d.channels // self.d.lanes):
            raise ValueError("the accumulation counter has 32 bits and counts clocks")
        self.acc_len = acc_len
        self.fpga.write_int("acc_len", acc_len)
        self.fpga.write_int("adc_chan_sel", adc)
        self.fpga.write_int("cnt_rst", 1)
        self.fpga.write_int("cnt_rst", 0)

    def wait(self, timeout: float = 30.0) -> None:
        """Until the BRAMs hold a clean accumulation. The counter runs before the first sync too, so
        acc_cnt alone proves nothing. At the sync it starts again in step with the spectra. The sum
        that was running then is too long. The one after it is good."""
        end = time.monotonic() + timeout

        def until(name: str, value: int) -> None:
            while self.fpga.read_uint(name) < value:
                if time.monotonic() > end:
                    raise TimeoutError(f"{name} stays below {value}: is there a clock, and a sync?")
                time.sleep(0.01)
        until("sync_cnt", 1)
        time.sleep(0.002)                                   # the sync takes a few spectra to get there
        until("acc_cnt", self.fpga.read_uint("acc_cnt") + 2)

    def read(self, tries: int = 5) -> np.ndarray:
        """One accumulation, channel 0 first, as uint64. The channels are dealt out to the BRAMs
        like cards. If the count moves during the readout, the parts do not belong together."""
        d = self.d
        depth = d.channels // d.lanes
        for _ in range(tries):
            before = self.fpga.read_uint("acc_cnt")
            lanes = [np.frombuffer(self.fpga.read(f"q{i + 1}", 8 * depth, 0), ">u8") for i in range(d.lanes)]
            if self.fpga.read_uint("acc_cnt") == before:
                return np.stack(lanes, axis=1).ravel().astype(np.uint64)
        raise RuntimeError("every readout was torn: accumulate for longer than a readout takes")

    def dbfs(self, words: np.ndarray) -> np.ndarray:
        """Accumulated words -> dBFS in each channel, same order."""
        full = (channel_gain(self.d) ** 2) * 2.0**self.d.acc_frac * self.acc_len
        with np.errstate(divide="ignore"):
            return 10 * np.log10(words.astype(float) / full)

    def mhz(self) -> np.ndarray:
        """Frequency of each channel, in the order the channels are read."""
        k = np.arange(self.d.channels)
        if self.d.is_complex:
            k = np.where(k < self.d.nfft // 2, k, k - self.d.nfft)
        return self.d.nco + k * self.d.spacing


def expected_scatter_db(acc_len: float) -> float:
    """Standard deviation of a noise floor after averaging, by the radiometer equation."""
    return 10 / np.log(10) / np.sqrt(acc_len)


def report(s: Spectrometer, words: np.ndarray) -> str:
    d = s.d
    f, level = s.mhz(), s.dbfs(words)
    order = np.argsort(f)
    f, level, words = f[order], level[order], words[order]
    k = int(np.argmax(level))
    mean = float(np.median(words)) / s.acc_len
    quiet = words[words < 1.5 * np.median(words)].astype(float)
    with np.errstate(divide="ignore"):
        floor = 10 * np.log10(np.median(10 ** (level / 10)))
    scatter = 10 / np.log(10) * quiet.std() / quiet.mean() if quiet.size and quiet.mean() else float("nan")
    lines = [f"{f[i]:.2f}" for i in np.flatnonzero(words > 2.0 * np.median(words)) if abs(i - k) > 8]
    return "\n".join([
        f"{d.name}: {d.channels} channels of {d.spacing * 1000:.0f} kHz, {s.acc_len} spectra, "
        f"{s.acc_len * s.spectrum_time() * 1e3:.3f} ms",
        f"strongest channel {f[k]:.2f} MHz, {level[k]:.2f} dBFS",
        f"floor {floor:.1f} dBFS per channel, {mean:.2f} of the accumulator's last bit per spectrum",
        f"scatter {scatter:.3f} dB, the radiometer equation says {expected_scatter_db(s.acc_len):.3f} dB",
        f"other lines: {', '.join(lines[:12]) or 'none'}" + (" MHz" if lines else ""),
    ])


def plot(s: Spectrometer, words: np.ndarray, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    order = np.argsort(s.mhz())
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(s.mhz()[order], s.dbfs(words)[order], lw=0.8)
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel(f"dBFS per {s.d.spacing * 1000:.0f} kHz channel")
    ax.set_title(f"{s.acc_len} spectra, {s.acc_len * s.spectrum_time() * 1e3:.2f} ms")
    ax.grid(alpha=0.3)
    fig.savefig(path, dpi=120, bbox_inches="tight")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--design", choices=DESIGNS, default="cx")
    ap.add_argument("--acc-len", type=int, default=1024, help="spectra to add up (default 1024)")
    ap.add_argument("--tone", type=float, default=800.16, help="MHz (default 800.16)")
    ap.add_argument("--level", type=float, default=-20.0, help="tone, dB below the ADC's full scale")
    ap.add_argument("--no-noise", action="store_true", help="model: no ADC noise")
    ap.add_argument("--nsd", type=float, default=NSD, help=f"model: ADC noise, dBFS/Hz (default {NSD:.0f})")
    ap.add_argument("--acc-frac", type=int, help="model: fraction bits kept by the accumulator")
    ap.add_argument("--acc-bits", type=int, help="model: width of the accumulator")
    ap.add_argument("--adc", type=int, default=3, help="0 ADC_D, 1 ADC_C, 2 ADC_B, 3 ADC_A (default)")
    ap.add_argument("--board", metavar="HOST", help="read a real board that CASPER's design runs on")
    ap.add_argument("--save", metavar="FILE", help="write MHz and dBFS as text")
    ap.add_argument("--plot", metavar="FILE", help="draw the spectrum (needs matplotlib)")
    args = ap.parse_args(argv)
    d = DESIGNS[args.design]
    if args.acc_frac is not None:
        d = replace(d, acc_frac=args.acc_frac)
    if args.acc_bits is not None:
        d = replace(d, acc_bits=args.acc_bits)
    if args.board:
        import casperfpga
        fpga = casperfpga.CasperFpga(args.board)
        fpga.get_system_information()
    else:
        fpga = SimFpga(d, tones=[(args.tone, 10 ** (args.level / 20))],
                       nsd=None if args.no_noise else args.nsd)
    s = Spectrometer(fpga, d)
    s.start(args.acc_len, args.adc)
    s.wait()
    words = s.read()
    print(("board " + args.board if args.board else "model") + ", " + report(s, words))
    if args.save:
        o = np.argsort(s.mhz())
        np.savetxt(args.save, np.column_stack([s.mhz()[o], s.dbfs(words)[o]]), fmt="%.5f")
    if args.plot:
        plot(s, words, args.plot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
