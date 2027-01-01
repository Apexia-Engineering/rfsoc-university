# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A bit-accurate Python model of CASPER's filter bank, FFT, power block and accumulator.

Every number is an integer, as it is in the FPGA, and every width, rounding and wrap follows the
scripts that draw the blocks in mlib_devel (casper_library/*.m). So you can see what a shift
schedule, a width or a binary point does to your spectrum before you wait for a build.

    python3 casper_dsp.py                a tone through a 2048-channel FFT, three shift schedules
    python3 casper_dsp.py levels         the same tone at ten levels, with no halving at all
    python3 casper_dsp.py quiet          noise that gets weaker, 10 dB at a time
    python3 casper_dsp.py order          six halvings, in three different places
    python3 casper_dsp.py sync 1073741826        where a tone goes with this sync period, in clocks

Two simplifications. The model works on whole frames, not on a stream, so it knows nothing about
latency. And it uses exact twiddle factors in the first two stages and rounded ones in all others,
where CASPER also has exact ones in a few places of the last, parallel stages.
"""
from __future__ import annotations

import sys
from math import gcd, log2

import numpy as np


# ---- rounding and wrapping, as the blue Convert block does them ----
def round_shift(v: np.ndarray, k: int, mode: str = "even") -> np.ndarray:
    """v / 2^k rounded to an integer. 'even': ties to even. 'inf': ties away from zero. 'truncate': down."""
    if k <= 0:
        return v << -k
    if mode == "truncate":
        return v >> k
    half = 1 << (k - 1)
    if mode == "inf":
        return (v + half - (v < 0)) >> k
    q, rest = v >> k, v & ((1 << k) - 1)
    return q + ((rest > half) | ((rest == half) & ((q & 1) == 1)))


def fit(v: np.ndarray, bits: int, overflow: str = "wrap") -> tuple[np.ndarray, np.ndarray]:
    """Force v into a signed word. Returns the word, and where it did not fit."""
    lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    bad = (v < lo) | (v > hi)
    if overflow == "saturate":
        return np.clip(v, lo, hi), bad
    return ((v - lo) & ((1 << bits) - 1)) + lo, bad


def quantize(x: np.ndarray, bits: int) -> np.ndarray:
    """A real array in -1 to 1 as signed integers with one integer bit: fix_bits_(bits-1)."""
    return np.clip(np.round(np.asarray(x) * 2.0 ** (bits - 1)), -(1 << (bits - 1)), (1 << (bits - 1)) - 1).astype(np.int64)


# ---- the polyphase filter: pfb_fir ----
def pfb_coeffs(size: int, taps: int, window: str = "hamming", fwidth: float = 1.0) -> np.ndarray:
    """The formula of pfb_coeff_gen_calc.m: a window times a sinc, sampled at half-integers."""
    total = taps << size
    win = {"hamming": np.hamming, "hanning": np.hanning, "boxcar": np.ones}[window](total)
    return win * np.sinc(fwidth * ((np.arange(total) + 0.5) / (1 << size) - taps / 2))


def pfb_bit_growth(coeffs: np.ndarray, size: int) -> int:
    """How far the block scales down: the next power of two above the largest gain of any sub-filter."""
    gain = np.abs(coeffs.reshape(-1, 1 << size)).sum(axis=0).max()
    return int(np.ceil(np.log2(max(gain, 1.0))))


def pfb(x: np.ndarray, size: int, taps: int, in_bits: int = 16, out_bits: int = 24, coeff_bits: int = 24,
        window: str = "hamming", rounding: str = "even") -> np.ndarray:
    """x: integers, one real stream. Returns frames of 2^size integers, one frame for each new 2^size samples."""
    n, c = 1 << size, pfb_coeffs(size, taps, window)
    ci = quantize(c, coeff_bits)
    frames = len(x) // n - taps + 1
    acc = sum(x[(np.arange(frames)[:, None] + t) * n + np.arange(n)] * ci[t * n:(t + 1) * n] for t in range(taps))
    drop = (in_bits - 1) + (coeff_bits - 1) + pfb_bit_growth(c, size) - (out_bits - 1)
    return fit(round_shift(acc, drop, rounding), out_bits)[0]


# ---- the FFT: fft, with its shift port ----
def bit_reverse(k: np.ndarray, bits: int) -> np.ndarray:
    out = np.zeros_like(k)
    for i in range(bits):
        out |= ((k >> i) & 1) << (bits - 1 - i)
    return out


def fft(re: np.ndarray, im: np.ndarray, shift: int, bits: int = 24, coeff_bits: int = 18,
        rounding: str = "even", overflow: str = "wrap") -> tuple[np.ndarray, np.ndarray, list[int]]:
    """Frames in the last axis. Bit s-1 of `shift` halves the output of stage s, so bit 0 is the FIRST stage.

    Returns real and imaginary integers in channel order, and the number of overflows in each stage.
    """
    re, im = np.atleast_2d(re).astype(np.int64), np.atleast_2d(im).astype(np.int64)
    n = re.shape[-1]
    stages, flags = int(log2(n)), []
    for s in range(1, stages + 1):
        groups, half = 1 << (s - 1), n >> s
        r, i = (v.reshape(v.shape[0], groups, 2, half) for v in (re, im))
        w = np.exp(-2j * np.pi * bit_reverse(np.arange(groups), s - 1) / (1 << s))[:, None]
        ar, ai, br, bi = r[:, :, 0], i[:, :, 0], r[:, :, 1], i[:, :, 1]
        if s <= 2:                                                   # times 1 or -j: wires, not multipliers
            wr, wi = np.round(w.real).astype(np.int64), np.round(w.imag).astype(np.int64)
            tr, ti = br * wr - bi * wi, br * wi + bi * wr
        else:
            wr, wi = quantize(w.real, coeff_bits), quantize(w.imag, coeff_bits)
            tr = fit(round_shift(br * wr - bi * wi, coeff_bits - 1, rounding), bits + 1)[0]
            ti = fit(round_shift(br * wi + bi * wr, coeff_bits - 1, rounding), bits + 1)[0]
        halve, bad, out = (shift >> (s - 1)) & 1, 0, []
        for pair in ((ar + tr, ar - tr), (ai + ti, ai - ti)):
            word, over = fit(round_shift(np.stack(pair, axis=2), halve, rounding), bits, overflow)
            out.append(word.reshape(re.shape))
            bad += int(over.sum())
        re, im = out
        flags.append(bad)
    order = bit_reverse(np.arange(n), stages)
    return re[:, order], im[:, order], flags


def ideal(re: np.ndarray, im: np.ndarray, shift: int) -> np.ndarray:
    """What the same FFT would give with no rounding and no limit, in the same units."""
    x = np.atleast_2d(re) + 1j * np.atleast_2d(im)
    return np.fft.fft(x, axis=-1) / 2.0 ** bin(shift & (x.shape[-1] - 1)).count("1")


# ---- power and simple_bram_vacc ----
def accumulate(re: np.ndarray, im: np.ndarray, bits: int = 24, acc_bits: int = 64, acc_bin_pt: int = 34) -> np.ndarray:
    """Sum of |X|^2 over the frames. The power block keeps 2*bits fraction bits, and counts an input of
    1.0 as 1.0. The accumulator throws away what is below its own binary point, at every addition."""
    power = re * re + im * im                                        # has 2*(bits-1) fraction bits
    drop = 2 * (bits - 1) - acc_bin_pt
    terms = power >> drop if drop >= 0 else power << -drop
    return np.array([int(v) % (1 << acc_bits) for v in terms.astype(object).sum(axis=0)], dtype=object)


# ---- sync periods: how long until every block is back at its start ----
def order(mapping) -> int:
    """How often a reordering must be applied until everything is back in place."""
    mapping, seen, result = [int(v) for v in mapping], set(), 1
    for start in range(len(mapping)):
        length, k = 0, start
        while k not in seen:
            seen.add(k)
            k, length = mapping[k], length + 1
        if length:
            result = result * length // gcd(result, length)
    return result


def reorder_orders(size: int, inputs: int, real: bool = False) -> list[int]:
    """Orders of the reorder blocks in an unscrambled fft (or fft_wideband_real) of 2^size points, 2^inputs at a time.

    Two belong to the bit reversal in the biplex part. The third is a rotation of the address bits.
    """
    if real:                                                         # the unscrambler sees half the channels
        size, inputs = size - 1, inputs - 1
    rows = size - 2 * inputs
    rotation = [(k << inputs) + j for j in range(1 << inputs) for k in range(1 << rows)]
    return [2, 2, order(rotation)]


def reorder_block(frames: np.ndarray, mapping, restarts=()) -> np.ndarray:
    """CASPER's reorder block: one memory, read and written at the same address on every clock.

    Word i of the output is word mapping[i] of the frame before. To make that work with one memory, the
    addresses change from frame to frame: mapping applied 0, 1, 2 ... times, until it is back where it
    began. A sync makes it begin again. `restarts` are the frames that start with a sync.
    """
    mapping = np.asarray(mapping)
    memory, address, out = np.zeros(frames.shape[1], frames.dtype), np.arange(len(mapping)), np.empty_like(frames)
    for k, frame in enumerate(frames):
        if k in restarts:
            address = np.arange(len(mapping))
        out[k] = memory[address]
        memory[address] = frame
        address = address[mapping]
    return out


def min_sync_period(size: int, inputs: int, taps: int = 1, acc_len: int = 1, real: bool = False) -> int:
    """Smallest sync period in clocks, from CASPER's sync memo: acc_len * taps * LCM(orders) * size / inputs."""
    lcm = 1
    for o in reorder_orders(size, inputs, real):
        lcm = lcm * o // gcd(lcm, o)
    return acc_len * taps * lcm * (1 << (size - inputs))


def sync_gen_times(value: int, clocks: int) -> list[int]:
    """When CASPER's sync_gen sends its syncs, with this constant or this value in sync_period_var.

    A counter runs from 0. A comparator tests it for equal, with one register behind it. That register
    clears the counter, and its rising edge is the sync. So the period is value + 2, and not value.
    """
    count, hit, out = 0, False, []
    for t in range(clocks):
        if hit:
            out.append(t)
        count, hit = (0 if hit else count + 1), count == value
    return out


def channel_after(channel: int, period: int, syncs: int, size: int = 11, inputs: int = 3) -> int:
    """The channel in which a tone is stored after so many further syncs, `period` clocks apart.

    Every sync begins a new FFT frame. The accumulators took their start from the FIRST sync only. So
    each clock of difference moves the spectrum by one row of the memory, which is 2^inputs channels.
    """
    rows, lanes = 1 << (size - inputs), 1 << inputs
    return (channel // lanes + syncs * period) % rows * lanes + channel % lanes


# ---- a signal to try things on ----
def tone_and_noise(n: int, channel: float, tone_dbfs: float, noise_dbfs: float, bits: int = 24, size: int = 11, seed: int = 1):
    """A complex tone plus noise, as integers. Levels are powers relative to a complex sine of amplitude 1."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    x = 10 ** (tone_dbfs / 20) * np.exp(2j * np.pi * channel * t / (1 << size))
    x = x + 10 ** (noise_dbfs / 20) * (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    return quantize(x.real, bits), quantize(x.imag, bits)


def db(power) -> np.ndarray:
    return 10 * np.log10(np.maximum(np.asarray(power, dtype=float), 1e-30))


def report(shift: int, tone_dbfs: float = -12.0, noise_dbfs: float = -50.0, bits: int = 18, size: int = 11, frames: int = 64) -> dict:
    """Mean spectrum of a tone in channel 300, referred back to the input, and what the flags say."""
    n = 1 << size
    re, im = tone_and_noise(n * frames, 300.0, tone_dbfs, noise_dbfs, bits, size)
    xr, xi, flags = fft(re.reshape(frames, n), im.reshape(frames, n), shift, bits)
    gain = n / 2.0 ** bin(shift & (n - 1)).count("1")
    spec = db(((xr.astype(float) ** 2 + xi.astype(float) ** 2).mean(axis=0)) / 4.0 ** (bits - 1) / gain ** 2)
    others = np.delete(spec, np.arange(298, 303))
    return {"spectrum": spec, "tone": float(spec[300]), "floor": float(np.median(others)), "worst": float(others.max()),
            "first": next((s + 1 for s, v in enumerate(flags) if v), None)}


def show_schedules() -> None:
    print("18-bit FFT, 2048 points. Tone -12 dBFS in channel 300, noise -50 dBFS in all (ideal floor -83.1)")
    print("shift schedule       tone     floor   largest other   first overflow")
    for sched in (0b00000000000, 0b10101010101, 0b11111111111):
        r = report(sched)
        first = f"stage {r['first']}" if r["first"] else "none"
        print(f"{sched:#015b}  {r['tone']:7.1f}  {r['floor']:7.1f}  {r['worst']:7.1f}         {first}")


def show_levels() -> None:
    print("24-bit FFT, 2048 points, no stage halves. Noise -100 dBFS in all (ideal floor -133.1)")
    print("tone in    tone read     floor    of")
    for level in range(-90, -10, 10):
        r = report(0, level, -100, 24, frames=8)
        print(f"{level:6d}  {r['tone']:10.1f}  {r['floor']:9.1f}   {0 if r['first'] is None else 1:3d}")


def show_quiet() -> None:
    print("18-bit FFT, 2048 points, every stage halves. Noise only. The floor should be 33.1 dB below it")
    print("noise in    floor    channels that are exactly 0")
    for level in range(-40, -91, -10):
        spec = report(2047, -200, level, 18, frames=64)["spectrum"]
        zero, mean = float(np.mean(spec < -290)), float(db(np.mean(10 ** (spec / 10))))
        print(f"{level:7d}  {'nothing' if zero == 1 else format(mean, '.1f'):>8s}    {100 * zero:3.0f} %")


def show_order() -> None:
    print("18-bit FFT, 2048 points, noise, six of eleven stages halve. Signal to arithmetic error in dB")
    print("which six        -20 dBFS   -40 dBFS   -60 dBFS")
    rng = np.random.default_rng(5)
    x = (rng.standard_normal((32, 2048)) + 1j * rng.standard_normal((32, 2048))) / np.sqrt(2)
    for name, sched in (("the first", 0b00000111111), ("every second", 0b10101010101), ("the last", 0b11111100000)):
        out = []
        for level in (-20, -40, -60):
            re, im = (quantize(v * 10 ** (level / 20), 18) for v in (x.real, x.imag))
            xr, xi, _ = fft(re, im, sched, 18)
            want = ideal(re, im, sched)
            out.append(float(db((abs(want) ** 2).mean() / (abs(xr + 1j * xi - want) ** 2).mean())))
        print(f"{name:14s}" + "".join(f"{v:11.1f}" for v in out))


def show_sync(period: int, clock_mhz: float = 245.76, spacing: float = 0.96, centre: float = 983.04) -> None:
    need = min_sync_period(11, 3, 4)
    print(f"2048 channels, 8 at a time, 4 taps: the period must be a multiple of {need} clocks")
    print(f"{period} clocks = {period / clock_mhz / 1e6:.4f} s, remainder {period % need}")
    for k in range(5):
        c = channel_after(300, period, k)
        print(f"  after sync {k + 1}: a tone in channel 300 is stored as channel {c}, {centre + spacing * (c if c < 1024 else c - 2048):.2f} MHz")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "schedules"
    if what == "sync":
        show_sync(int(sys.argv[2]) if len(sys.argv) > 2 else 1 << 30)
    else:
        {"schedules": show_schedules, "levels": show_levels, "quiet": show_quiet, "order": show_order}[what]()
