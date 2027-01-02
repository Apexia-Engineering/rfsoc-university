#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A model of one RF-ADC built from eight sub-ADCs that take turns, and of the loops that match them.

It is a teaching model, not AMD's algorithm. AMD publishes what the blocks do, what they need and
when to freeze them (PG269), but not the loop itself. The structure here (compare the average size
of the samples, compare the average size of the steps between neighbours, correct a little, repeat)
follows from the problem, and the sizes of the errors are choices.

Sample n comes from sub-ADC k = n mod 8, which has gain g[k] and samples skew[k] femtoseconds late.
For an input tone, the output holds the tone times

    G[m] = mean over k of  g[k] exp(j 2 pi f skew[k]) exp(-j 2 pi k m / 8)

at the frequencies f + m fs/8. G[0] is the channel's own gain and phase. The rest are spurs.

    python3 sub_adc.py gap | bursts | warm | special
"""
from __future__ import annotations

import sys

import numpy as np

FS = 4915.2e6
N_SUB = 8
T = 1 / FS
UPDATE = 1 << 17                 # samples per step of the loop, 26.7 us
LOOP = UPDATE / (1 << 22)        # the loop forgets in about 2**22 samples, 0.85 ms
NOISE_DBFS = -154.0 + 10 * np.log10(FS / 2)      # DS926's idle noise over the first zone: -60.1 dBFS


class SubAdc:
    """Errors, corrections and the two loops. Skews are in seconds."""

    def __init__(self, f=1500e6, level_dbfs=-6.0, skew_fs=50.0, gain_rms=5e-4, tc_skew_fs=1.5, seed=1):
        rng = np.random.default_rng(seed)
        self.f = f
        self.level = level_dbfs
        self.skew = rng.normal(0, skew_fs * 1e-15, N_SUB)
        self.gain = 1 + rng.normal(0, gain_rms, N_SUB)
        self.tc = rng.normal(0, tc_skew_fs * 1e-15, N_SUB)          # seconds per deg C
        self.fix_skew = np.zeros(N_SUB)
        self.fix_gain = np.ones(N_SUB)
        self.frozen = False
        self.rng = np.random.default_rng(seed + 1)

    # -- what is left after correction
    def left(self, rise=0.0):
        return self.gain * self.fix_gain, self.skew + self.tc * rise - self.fix_skew

    def images(self, rise=0.0, f=None):
        """G[0..7]: the channel's complex gain, then the seven image gains."""
        g, skew = self.left(rise)
        return np.fft.fft(g * np.exp(2j * np.pi * (f or self.f) * skew)) / N_SUB

    def channel_phase(self, rise=0.0):
        return float(np.degrees(np.angle(self.images(rise)[0])))

    def worst_spur_dbc(self, rise=0.0):
        g = np.abs(self.images(rise))
        return float(20 * np.log10(g[1:].max() / g[0]))

    # -- samples, for checking the formulas above and for the special frequencies
    def sample(self, n, theta=0.0, noise_dbfs=NOISE_DBFS, rise=0.0, f=None, signal=True):
        k = np.arange(n) % N_SUB
        g, skew = self.left(rise)
        t = np.arange(n) * T + skew[k]
        a = 10 ** (self.level / 20) if signal else 0.0
        x = a * g[k] * np.cos(2 * np.pi * (f or self.f) * t + theta)
        sigma = 10 ** (noise_dbfs / 20) / np.sqrt(2)     # a full-scale sine has power 1/2
        return x + self.rng.normal(0, sigma, n)

    # -- the loops
    def measure(self, signal: bool, rise=0.0):
        """Mean size of sub-ADC k's samples, and of its step from sub-ADC k-1, over one update.

        With a tone the converter's noise moves these averages very little. With only noise at the
        input they scatter as the mean size of n Gaussian values does: by sqrt(pi/2 - 1) / sqrt(n).
        """
        n = UPDATE / N_SUB
        if signal:
            g, skew = self.left(rise)
            gap = T + skew - np.roll(skew, 1)
            size = g
            step = np.sqrt(g**2 + np.roll(g, 1) ** 2 - 2 * g * np.roll(g, 1) * np.cos(2 * np.pi * self.f * gap))
            a = 10 ** (self.level / 20)
            noise = 10 ** (NOISE_DBFS / 20) / np.sqrt(2)
            size = size + self.rng.normal(0, noise / (a * 2 / np.pi) / np.sqrt(n), N_SUB)
            step = step + self.rng.normal(0, np.sqrt(2) * noise / (a * 2 / np.pi) / np.sqrt(n), N_SUB)
        else:
            scatter = np.sqrt(np.pi / 2 - 1) / np.sqrt(n)
            size = self.fix_gain * (1 + self.rng.normal(0, scatter, N_SUB))
            step = 1 + self.rng.normal(0, scatter, N_SUB)
        return size, step

    def update(self, signal: bool, rise=0.0):
        """One step of the background calibration, unless it is frozen."""
        if self.frozen:
            return
        size, step = self.measure(signal, rise)
        self.fix_gain = self.fix_gain * (1 - LOOP * (size / size.mean() - 1))
        # A longer gap between two samples makes a bigger step: d ln(step) / d gap = (w/2) cot(w T/2)
        w = 2 * np.pi * self.f
        gap_error = (step / step.mean() - 1) / (w / 2 / np.tan(w * T / 2))
        late = np.cumsum(gap_error)                                  # skew of k, relative to sub-ADC 7
        self.fix_skew = self.fix_skew + LOOP * (late - late[0])      # this model takes sub-ADC 0 as its clock


def run(adc: SubAdc, plan, rise=lambda _t: 0.0, every=1):
    """Run the loops through `plan`, a list of (milliseconds, signal on, frozen). Returns arrays."""
    t, out = 0.0, []
    for ms, signal, frozen in plan:
        adc.frozen = frozen
        for i in range(int(round(ms * 1e-3 * FS / UPDATE))):
            adc.update(signal, rise(t))
            t += UPDATE * T
            if i % every == 0:
                out.append((t * 1e3, adc.channel_phase(rise(t)), adc.worst_spur_dbc(rise(t))))
    return np.array(out).T


def gap_demo():
    print("signal for 8 ms, a pause of 20 ms, signal again for 8 ms; 1500 MHz at 4915.2 MSPS (model)")
    print(f"{'':28s}{'phase of the channel':>22s}{'worst spur':>14s}")
    for name, freeze in (("calibration left running", False), ("frozen during the pause", True)):
        adc = SubAdc()
        start = adc.channel_phase(), adc.worst_spur_dbc()
        rows = [("before the loops run", *start)]
        for label, plan in (("after 8 ms of signal", (8, True, False)), ("end of the pause", (20, False, freeze)),
                            ("8 ms after the signal returns", (8, True, False))):
            _, ph, sp = run(adc, [plan])
            rows.append((label, ph[-1], sp[-1]))
        print(name)
        for label, ph, sp in rows:
            print(f"  {label:30s}{ph:14.3f} deg{sp:11.1f} dBc")


def bursts_demo():
    print("bursts of 8 ms with gaps of 20 ms, calibration never frozen, phase in degrees (model)")
    times = (0.5, 1, 2, 4, 8)
    print(f"{'':7s}{'0 ms':>8s}" + "".join(f"{f'{t:g} ms':>10s}" for t in times))
    adc = SubAdc()
    run(adc, [(8, True, False)])
    zero = adc.channel_phase()
    for burst in range(1, 5):
        run(adc, [(20, False, False)])
        row = [adc.channel_phase() - zero]
        t, ph, _ = run(adc, [(8, True, False)])
        row += [ph[np.argmin(np.abs(t - v))] - zero for v in times]
        row = [round(v, 2) + 0.0 for v in row]                       # + 0.0 turns -0.00 into +0.00
        print(f"burst {burst}{row[0]:+8.2f}" + "".join(f"{v:+10.2f}" for v in row[1:]))


def warm_demo():
    print("calibrated at the start, then frozen; 1500 MHz at 4915.2 MSPS (model)")
    adc = SubAdc()
    run(adc, [(8, True, False)])
    zero = adc.channel_phase()
    print(f"{'rise':>8s}{'phase change':>16s}{'worst spur':>14s}")
    for rise in (0, 5, 10, 20, 30, 40):
        print(f"{rise:6d} C{adc.channel_phase(rise) - zero:13.3f} deg{adc.worst_spur_dbc(rise):10.1f} dBc")


def special_demo():
    print("uncalibrated, N = 32768, the phase the channel reports for an input at four start phases (model)")
    n = 32768
    adc = SubAdc()
    print(f"{'input':>12s}{'0 deg':>10s}{'45 deg':>10s}{'90 deg':>10s}{'135 deg':>10s}{'spread':>12s}")
    for f in (1500.0, 1535.85, 1536.0):
        k = round(f * 1e6 / FS * n)
        errs = []
        for theta in (0, 45, 90, 135):
            x = adc.sample(n, np.radians(theta), noise_dbfs=-200, f=k * FS / n)
            errs.append(np.degrees(np.angle(np.fft.fft(x)[k] * np.exp(-1j * np.radians(theta)))))
        print(f"{k * FS / n / 1e6:8.2f} MHz" + "".join(f"{e:10.4f}" for e in errs) + f"{max(errs) - min(errs):12.4f}")


if __name__ == "__main__":
    demos = {"gap": gap_demo, "bursts": bursts_demo, "warm": warm_demo, "special": special_demo}
    if len(sys.argv) != 2 or sys.argv[1] not in demos:
        raise SystemExit(__doc__)
    demos[sys.argv[1]]()
