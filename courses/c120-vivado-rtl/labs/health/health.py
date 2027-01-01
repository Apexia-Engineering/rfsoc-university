#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Nine checks on a capture before you believe its spectrum. 120 module 16.

    python3 health.py capture.npy                complex floats, or 16-bit I and Q in two columns
    python3 health.py --demo stuck-bit           make a broken capture and check it
    python3 health.py --list                     the faults --demo knows

Each check is something an experienced engineer does by eye: does the converter look alive, is
the word the right way round, are the lanes in order? A tone somewhere in the capture helps,
because several faults can only be seen on a signal.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

import numpy as np

FULL = 32768


@dataclass
class Finding:
    check: str
    ok: bool | None                     # None: cannot tell from this capture
    text: str

    def __post_init__(self) -> None:
        if self.ok is not None:
            self.ok = bool(self.ok)     # a NumPy bool is not `True`

    def __str__(self) -> str:
        return f"{ {True: 'ok', False: 'LOOK', None: '?'}[self.ok]:5}{self.check:12}{self.text}"


def to_codes(x: np.ndarray) -> np.ndarray:
    """(n, 2) signed 16-bit codes from complex floats in -1 to 1, or from codes."""
    x = np.asarray(x)
    if np.iscomplexobj(x):
        x = np.stack([x.real, x.imag], axis=1) * FULL
    return np.round(x).astype(np.int64)


def alive(c: np.ndarray) -> Finding:
    kinds = [len(np.unique(c[:, k])) for k in (0, 1)]
    dead = [name for name, n in zip("IQ", kinds) if n <= 2]
    return Finding("alive", not dead, f"{kinds[0]} different I codes, {kinds[1]} different Q codes"
                   + (f": stuck: {' and '.join(dead)}" if dead else ""))


def aligned(c: np.ndarray) -> Finding:
    """A Gen 3 RF-ADC has 14 bits at the top of a 16-bit word. Decimation fills the two below."""
    size = np.bitwise_or.reduce(np.abs(c).ravel())
    zeros = next((b for b in range(16) if size >> b & 1), 16)
    top = int(np.abs(c).max())
    small = 0 < top < 64
    text = f"largest code {top}, {zeros} low bits always 0"
    return Finding("alignment", not small, text + (": 54 dB below full scale or less. Is it weak, or shifted right?" if small else ""))


def clipped(c: np.ndarray) -> Finding:
    """Two different things. Codes at the rails are arithmetic that saturated behind the mixer. An ADC that
    clips never gets there: one real tone has half its amplitude in I/Q, so a full ADC is -6.0 dBFS here, and
    a tone clipped to a square wave is -3.9. So the level has to tell. A small overload of several tones at
    once can stay below the line: for that, watch the converter's own over_range flag."""
    hits = int(np.sum((c >= 32764) | (c <= -32765)))
    level = 10 * np.log10(max(np.mean(np.sum((c / FULL) ** 2, axis=1)), 1e-12))
    hot = level > -5.9
    return Finding("clipping", hits == 0 and not hot, f"{hits} codes at the rails, {level:.1f} dBFS in all"
                   + (": an ADC that does not clip gives one real tone -6.0 at most" if hot else ""))


def offset(c: np.ndarray) -> Finding:
    dc = c.mean(axis=0) / FULL
    ac = np.sqrt(np.mean((c / FULL - dc) ** 2))
    bad = np.abs(dc).max() > max(0.02, 0.5 * ac)
    return Finding("offset", not bad, f"mean I {dc[0]:+.4f}, Q {dc[1]:+.4f} of full scale")


def wraps(c: np.ndarray) -> Finding:
    """Full scale to full scale between neighbours is a wrap or a lost sign, not a signal you have."""
    step = np.abs(np.diff(c, axis=0))
    n, tall = int(np.sum(step > 1.5 * FULL)), np.abs(c).max() > 0.9 * FULL
    return Finding("wrapping", not (n and tall), f"{n} steps larger than 1.5 x full scale"
                   + (": wrapped round, or clipped very hard" if n and tall else ""))


def spectrum(x: np.ndarray) -> np.ndarray:
    n = len(x)
    w = np.blackman(n)
    return np.abs(np.fft.fft(x * w)) / w.sum()


def iq(c: np.ndarray) -> Finding:
    """I alone, Q alone, or I equal to Q: the spectrum is a mirror of itself about the centre."""
    x = (c[:, 0] + 1j * c[:, 1]) / FULL
    x = x - x.mean()
    s = spectrum(x)
    k = int(np.argmax(s))
    n = len(s)
    if s[k] < 30 * np.median(s) or min(k, n - k) < 8:
        return Finding("I and Q", None, "no tone away from the centre to judge by")
    lo = (n - k) % n
    image = s[max(lo - 2, 0):lo + 3].max()
    db = 20 * np.log10(image / s[k])
    return Finding("I and Q", db < -40, f"image of the strongest line {db:.0f} dB below it"
                   + ("" if db < -40 else ": I and Q are not a pair"))


def lanes(c: np.ndarray) -> Finding:
    """Lines at the tone plus multiples of fs / 8: in a beat of 2, 4 or 8, something repeats every beat."""
    x = (c[:, 0] + 1j * c[:, 1]) / FULL
    n = len(x) // 8 * 8
    s = spectrum(x[:n])
    k = int(np.argmax(s))
    if s[k] < 30 * np.median(s):
        return Finding("lanes", None, "no tone to judge by")
    worst = max((s[(k + m * n // 8 + np.arange(-2, 3)) % n].max(), m) for m in range(1, 8))
    db = 20 * np.log10(worst[0] / s[k])
    return Finding("lanes", db < -45, f"strongest line at the tone + m x fs/8: {db:.0f} dBc"
                   + ("" if db < -45 else f", m = {worst[1]}: the order inside a beat is wrong"))


def phase(c: np.ndarray, window: int = 32) -> Finding:
    """Module 11's gap finder in short form."""
    x = (c[:, 0] + 1j * c[:, 1]) / FULL
    n = len(x)
    s = spectrum(x)
    k = int(np.argmax(s))
    if s[k] < 30 * np.median(s):
        return Finding("continuity", None, "no tone to judge by")
    y = x * np.exp(-2j * np.pi * k * np.arange(n) / n)
    acc = np.concatenate([[0], np.cumsum(y)])
    m = (acc[window:] - acc[:-window]) / window
    turn = np.angle(m[window:] * np.conj(m[:-window])) / (2 * np.pi)
    jump = np.abs((turn - np.median(turn) + 0.5) % 1 - 0.5)
    at = int(np.argmax(jump)) + window
    return Finding("continuity", bool(jump.max() < 0.03), "phase runs on evenly" if jump.max() < 0.03 else
                   f"phase jumps by {360 * jump.max():.0f} degrees near sample {at}")


def repeats(c: np.ndarray) -> Finding:
    same = np.all(c[1:] == c[:-1], axis=1)
    share = float(np.mean(same))
    longest = max((len(r) for r in "".join("1" if v else "0" for v in same).split("0")), default=0) + 1
    bad = share > 0.2 or longest > 8
    return Finding("repeats", not bad, f"{100 * share:.1f} % of samples equal the one before, longest run {longest}")


CHECKS = [alive, aligned, clipped, offset, wraps, repeats, iq, lanes, phase]


def check(x: np.ndarray) -> list[Finding]:
    c = to_codes(x)
    first = alive(c)
    return [first] if np.all(c == c[0]) else [f(c) for f in CHECKS]


# ------------------------------------------------------------------------ broken on purpose
def good(n: int = 4096, seed: int = 4, offset_mhz: float = 71.2, amp: float = 0.25) -> np.ndarray:
    """Simulated: 1300 MHz at gain 0.25 or so, 307.2 MSPS, -69 dBFS of noise. (n, 2) codes."""
    rng = np.random.default_rng(seed)
    s = np.sqrt(10 ** -6.9 / 2)
    return to_codes(good_tone(n, offset_mhz, amp) + s * (rng.standard_normal(n) + 1j * rng.standard_normal(n)))


def good_tone(n: int = 4096, offset_mhz: float = 71.2, amp: float = 0.25) -> np.ndarray:
    return amp * np.exp(2j * np.pi * (offset_mhz / 307.2 * np.arange(n) + 0.1))


def swap16(c: np.ndarray) -> np.ndarray:
    u = c & 0xFFFF
    u = (u >> 8 | u << 8) & 0xFFFF
    return np.where(u > 32767, u - 65536, u)


def _shift_lane(c: np.ndarray) -> np.ndarray:
    """One lane of four is registered once too often: it carries the sample of the beat before."""
    out = c.copy()
    out[5::4] = c[1:-4:4]
    return out


def _clipped_adc(c: np.ndarray, drive_db: float = 3.0) -> np.ndarray:
    """The same tone, 3 dB too strong for the ADC. Clip the real samples at 4915.2 MSPS, then mix and decimate."""
    n, rate, nco = len(c), 4915.2, 1228.8
    k = round((1300.0 - nco) / (rate / 16) * n)         # a whole number of cycles
    t = np.arange(16 * n)
    x = np.clip(10 ** (drive_db / 20) * np.cos(2 * np.pi * (n * 4 + k) * t / (16 * n)), -1, 1)
    z = np.fft.fft(x)[n * 4 - n // 2:n * 4 + n // 2]    # 307.2 MHz around the NCO, which is rate / 4
    z = np.fft.ifft(np.fft.ifftshift(z)) / 16
    return to_codes(z) + (c - to_codes(good_tone(len(c))))


FAULTS = {
    "none": ("nothing is wrong", lambda c: c),
    "dead-input": ("the stream is not connected, so it reads a constant", lambda c: np.full_like(c, -4)),
    "stuck-q": ("Q is tied to 0", lambda c: c * [1, 0]),
    "q-is-i": ("I goes to both halves of the word", lambda c: c[:, [0, 0]]),
    "bytes-swapped": ("big-endian where little-endian was meant", swap16),
    "unsigned": ("the sign bit is lost: two's complement read as offset binary", lambda c: (c & 0xFFFF) - 32768),
    "shifted-right": ("a shift by 8 bits too many somewhere: 48 dB are gone", lambda c: c >> 8),
    "lanes-reversed": ("the 4 samples of a beat come out newest first", lambda c: c[:len(c) // 4 * 4].reshape(-1, 4, 2)[:, ::-1].reshape(-1, 2)),
    "lane-late": ("one lane of 4 is a clock late: a register on one path and not on the others", _shift_lane),
    "gap": ("20 samples are missing", lambda c: np.concatenate([c[:2000], c[2020:]])),
    "held": ("every sample is taken twice: a valid bit is ignored", lambda c: np.repeat(c[:len(c) // 2], 2, axis=0)),
    "clipped": ("a gain behind the mixer makes the signal 3.5 dB larger than full scale", lambda c: np.clip(c * 6, -32768, 32764)),
    "adc-clipped": ("the input is 3 dB too strong, and the ADC clips it in front of the mixer", _clipped_adc),
}


def report(found: list[Finding]) -> str:
    return "\n".join(map(str, found))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--demo", choices=FAULTS)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    if a.list:
        print("\n".join(f"{name:16}{what}" for name, (what, _) in FAULTS.items()))
        return 0
    if not (a.file or a.demo):
        ap.error("give a file, or --demo")
    found = check(FAULTS[a.demo][1](good()) if a.demo else np.load(a.file, allow_pickle=False))
    print(report(found))
    return 1 if any(f.ok is False for f in found) else 0


if __name__ == "__main__":
    raise SystemExit(main())
