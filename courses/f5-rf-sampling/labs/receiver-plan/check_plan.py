#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Design review for the F5 capstone: a receiver that covers 3300 to 4200 MHz with one RF-ADC.

    python3 check_plan.py work/plan.json          every check, then the simulated receiver
    python3 check_plan.py work/plan.json --spectrum    also list every line the receiver reports

First the arithmetic of modules 1, 6 and 8 is checked against the requirements. Then a scene of
real signals goes through a model of the whole receiver, and every line it reports must be a
signal that is really there, at the right frequency and level. Needs NumPy.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

LABS = Path(__file__).resolve().parents[1]
for p in (LABS, LABS / "planner", LABS / "cascade" / "solution"):
    sys.path.insert(0, str(p))
import cascade  # noqa: E402
import ds926  # noqa: E402
import planner  # noqa: E402
import rfs  # noqa: E402

# ------------------------------------------------------------------ the requirements
BAND = (3300.0, 4200.0)         # MHz to cover
MAX_RATE = 1228.8               # MSPS complex, the most the logic behind it will take
MAX_RESONATORS = 6              # the sharpest analog filter that may be bought
REJECTION = 65.0                # dB, at every frequency that folds onto an output
MAX_NF = 4.0                    # dB, at high gain
STRONG_HIGH_GAIN = -30.0        # dBm at the connector with the DSA at its normal setting
STRONG_LOW_GAIN = -15.0         # dBm at the connector with the DSA at its strong-signal setting
HEADROOM = 3.0                  # dB kept between a strong signal and full scale
ANALOG_BANDWIDTH = 6000.0       # MHz, the RF-ADC's full-power bandwidth, DS926
REPORT_ABOVE = -100.0           # dBm at the connector: the receiver reports every line above this
# The scene, as (MHz, dBm at the connector, what it is). None is in the plan; all are on the air.
SCENE = [
    (3412.5, -92.0, "a weak carrier in the band"),
    (4012.5, -95.0, "another weak carrier in the band"),
    (4150.0, -32.0, "a strong carrier in the band"),
    (942.5, -35.0, "a cellular carrier near 900 MHz"),
    (5785.0, -40.0, "a Wi-Fi carrier near 5.8 GHz"),
]
N, AVERAGES = 1 << 15, 8


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class Setting:
    """One position of the receiver: an analog filter and a DDC setting behind it."""
    name: str
    filter_mhz: tuple[float, float]
    resonators: int
    nco_mhz: float
    decimation: int
    mirrored: bool              # does the plan say the spectrum arrives mirrored?

    def rejection_db(self, f: float) -> float:
        """Attenuation of the analog filter at f: a Chebyshev band-pass with 0.1 dB of ripple."""
        x = planner.bandpass_ratio(*self.filter_mhz, f)
        t = math.cosh(self.resonators * math.acosh(x)) if x > 1 else math.cos(self.resonators * math.acos(x))
        return 10 * math.log10(1 + (10 ** 0.01 - 1) * t * t)

    def output(self, fs: float) -> tuple[float, float]:
        """What the DDC passes, in the first zone: 80 % of the decimated band about the NCO."""
        half = 0.4 * fs / self.decimation
        return max(self.nco_mhz - half, 0.0), min(self.nco_mhz + half, fs / 2)


class Plan:
    def __init__(self, path: Path):
        d = json.loads(path.read_text(encoding="utf-8"))
        self.ref, self.n, self.m = d["reference_mhz"], d["pll"]["N"], d["pll"]["M"]
        self.fs = self.ref * self.n / self.m
        self.zone = d["nyquist_zone"]
        self.dsa, self.dsa_strong = d["dsa_db"], d["dsa_strong_db"]
        self.stages = [cascade.Stage(s["name"], s["gain_db"], s["nf_db"], s.get("iip3_dbm", math.inf))
                       for s in d["front_end"]]
        self.gain = sum(s.gain_db for s in self.stages)
        # The parts behind the last band filter: nothing stops their noise in the other Nyquist zones.
        last = max((i for i, s in enumerate(d["front_end"]) if s.get("band_filter")), default=-1)
        self.unfiltered = self.stages[last + 1:]
        self.settings = [Setting(s["name"], tuple(s["filter_mhz"]), s["resonators"], s["nco_mhz"],
                                 s["decimation"], s["mirrored"]) for s in d["settings"]]

    def to_rf(self, f: float) -> float:
        """The input frequency that lands at f, if it came from the plan's Nyquist zone."""
        base = (self.zone - 1) * self.fs / 2
        return base + f if self.zone % 2 else base + self.fs / 2 - f

    def rf_span(self, s: Setting) -> tuple[float, float]:
        """The RF range a setting really delivers: inside its filter and inside its DDC."""
        a, b = sorted(self.to_rf(x) for x in s.output(self.fs))
        return max(a, s.filter_mhz[0]), min(b, s.filter_mhz[1])

    def folded_noise(self) -> float:
        """Noise that the unfiltered parts add from the other Nyquist zones, as part of the noise
        factor at the connector. They are taken to pass everything the RF-ADC passes, 0 to 6 GHz."""
        zones = ANALOG_BANDWIDTH / (self.fs / 2)
        behind = cascade.lin(cascade.friis(self.unfiltered) + sum(s.gain_db for s in self.unfiltered))
        return max(zones - 1, 0) * (behind - 1) / cascade.lin(self.gain)

    def noise_figure(self, folded: bool = True) -> float:
        adc = cascade.Stage("RF-ADC", 0.0, cascade.adc_noise_figure(ds926.FULL_SCALE_DBM, ds926.NSD_IDLE))
        dsa = [cascade.Stage("DSA", -self.dsa, self.dsa)] if self.dsa else []
        nf = cascade.friis([*self.stages, *dsa, adc])
        return cascade.dbv(cascade.lin(nf) + self.folded_noise()) if folded else nf


# ------------------------------------------------------------------ arithmetic checks
def review(p: Plan) -> list[Check]:
    out = []

    def check(name, ok, detail):
        out.append(Check(name, bool(ok), detail))

    vco = p.ref * p.n
    check("sample clock", planner.VCO_MIN <= vco <= planner.VCO_MAX and 13 <= p.n <= 160
          and p.m in (2, 3, *range(4, 65, 2)) and planner.FS_MIN <= p.fs <= planner.FS_MAX,
          f"{p.ref} x {p.n} = {vco:.1f} MHz VCO, / {p.m} = {p.fs:.2f} MSPS")
    whole = planner.plan(*BAND, p.fs)
    check("one Nyquist zone", whole.one_zone and whole.zone == p.zone,
          f"3300 to 4200 MHz is in zone {whole.zone}, the plan says {p.zone}" if whole.one_zone else
          "a zone edge cuts through 3300 to 4200 MHz, so the band folds onto itself")
    gaps, at = [], BAND[0]
    for a, b in sorted(span for s in p.settings if (span := p.rf_span(s))[1] > span[0]):
        if a > at + 1e-6:
            gaps.append(f"{at:.1f} to {a:.1f}")
        at = max(at, b)
    if at < BAND[1] - 1e-6:
        gaps.append(f"{at:.1f} to {BAND[1]:.1f}")
    check("coverage", not gaps, "no gaps" if not gaps else "nothing receives " + ", ".join(gaps) + " MHz")
    for s in p.settings:
        rate = p.fs / s.decimation
        check(f"{s.name}: output rate", s.decimation in planner.DECIMATIONS and rate <= MAX_RATE,
              f"{rate:.1f} MSPS complex")
        check(f"{s.name}: filter", s.resonators <= MAX_RESONATORS, f"{s.resonators} resonators")
        a, b = p.rf_span(s)
        worst = min((s.rejection_db(abs(k * p.fs + sign * f)) for k in range(0, 3) for sign in (1, -1)
                     for f in (a, b, (a + b) / 2) if abs(abs(k * p.fs + sign * f) - f) > 1e-6), default=0.0)
        check(f"{s.name}: alias rejection", worst >= REJECTION, f"{worst:.0f} dB at the worst folding frequency")
        check(f"{s.name}: orientation", s.mirrored == (p.zone % 2 == 0),
              "the plan and the zone agree" if s.mirrored == (p.zone % 2 == 0) else
              f"zone {p.zone} {'is' if p.zone % 2 == 0 else 'is not'} mirrored")
    nf = p.noise_figure()
    extra = nf - p.noise_figure(folded=False)
    check("noise figure", nf <= MAX_NF, f"{nf:.2f} dB, at most {MAX_NF:.0f}"
          + (f"; {extra:.1f} dB of it is amplifier noise folding in from other zones" if extra > 0.5 else ""))
    fs_in = ds926.FULL_SCALE_DBM - p.gain + p.dsa
    check("headroom, high gain", STRONG_HIGH_GAIN <= fs_in - HEADROOM,
          f"{STRONG_HIGH_GAIN:.0f} dBm arrives {fs_in - STRONG_HIGH_GAIN:.1f} dB below full scale")
    fs_in = ds926.FULL_SCALE_DBM - p.gain + p.dsa_strong
    pin = STRONG_LOW_GAIN + p.gain
    check("headroom, strong signals", STRONG_LOW_GAIN <= fs_in - HEADROOM,
          f"{STRONG_LOW_GAIN:.0f} dBm arrives {fs_in - STRONG_LOW_GAIN:.1f} dB below full scale with the DSA at {p.dsa_strong:.0f} dB")
    safe = pin <= ds926.FULL_SCALE_DBM or (p.dsa_strong >= 15 and pin <= 14.6)
    check("RF-ADC input limit", safe and 0 <= p.dsa_strong <= 27,
          f"{pin:+.1f} dBm at the pins; above +1 dBm the data sheet asks for a DSA of 15 dB or more, and +14.6 dBm at most")
    return out


# ------------------------------------------------------------------ the simulated receiver
def receive(p: Plan, s: Setting, scene=SCENE, seed: int = 7) -> list[tuple[float, float]]:
    """(MHz, dBm at the connector) of every line the receiver reports in one setting.

    Sampling folds every input by itself, and a converter's distortion has no memory, so the
    whole chain can be computed at the sample instants."""
    rng = np.random.default_rng(seed)
    n, fs = N * AVERAGES, p.fs
    to_dbfs = p.gain - p.dsa - ds926.FULL_SCALE_DBM         # connector dBm to dBFS
    tones = [(f, dbm - s.rejection_db(f) + to_dbfs, 0.3 + i) for i, (f, dbm, _) in enumerate(scene)]
    front = (cascade.dbv(cascade.lin(cascade.friis(p.stages)) + p.folded_noise())
             + cascade.KT_DBM_HZ + to_dbfs)                 # front-end noise, dBFS/Hz
    nsd = rfs.power_sum(front, ds926.NSD_IDLE)
    adc = rfs.Adc(fs=fs, bits=14, nsd=nsd, jitter_fs=75.0, hd2=ds926.at(ds926.HD2, 4150) + 1,
                  hd3=ds926.at(ds926.HD3, 4150) + 2, offsets=8e-5 * rng.standard_normal(8),
                  gains=1 + 1.2e-4 * rng.standard_normal(8), ref_spur=(p.ref, ds926.PLL_REF_SPUR_NEAR), seed=seed)
    x = adc.sample(tones, n)
    _, power = rfs.spectrum(x, AVERAGES)
    f = np.arange(N // 2 + 1) * fs / N
    a, b = s.output(fs)
    p_in = np.where((f >= a) & (f <= b), power, 0.0)
    out = []
    while True:
        k = int(np.argmax(p_in))
        level = rfs.line_level(power, k) - to_dbfs          # back to dBm at the connector
        if p_in[k] <= 0 or rfs.db(p_in[k]) - to_dbfs < REPORT_ABOVE - 1:
            return out
        rf = p.to_rf(f[k])
        if s.mirrored != (p.zone % 2 == 0):             # the axis is drawn the wrong way round
            rf = p.to_rf(a) + p.to_rf(b) - rf
        if level > REPORT_ABOVE and s.filter_mhz[0] - 1 <= rf <= s.filter_mhz[1] + 1:
            out.append((float(rf), level))
        p_in[max(k - 8, 0):k + 9] = 0


def explain(p: Plan, rf: float) -> str:
    """Which signal and which rule could make a line that is not in the scene?"""
    for s in p.settings:                                # is the axis drawn the wrong way round?
        a, b = s.output(p.fs)
        for f, _, what in SCENE:
            if s.mirrored != (p.zone % 2 == 0) and abs(p.to_rf(a) + p.to_rf(b) - rf - f) < 0.3:
                return f"it is {what} at {f} MHz, drawn on a mirrored axis"
    lands = rfs.fold(rf, p.fs)
    for f, _, what in SCENE:
        for name, product in (("an alias of", f), ("the second harmonic of", 2 * f), ("the third harmonic of", 3 * f)):
            if abs(rfs.fold(product, p.fs) - lands) < 0.3 and abs(f - rf) > 1:
                return f"it is {name} {what} at {f} MHz"
        for sign in (1, -1):
            if abs(rfs.fold(f + sign * p.ref, p.fs) - lands) < 0.3:
                return f"it is a PLL reference spur of {what} at {f} MHz"
        for k in range(1, 8):
            if abs(rfs.fold(f + k * p.fs / 8, p.fs) - lands) < 0.3:
                return f"it is an interleaving image of {what} at {f} MHz"
    return "no signal in the scene explains it"


def simulate(p: Plan) -> tuple[list[Check], dict[str, list[tuple[float, float]]]]:
    seen = {s.name: receive(p, s) for s in p.settings}
    out = []
    wanted = [(f, dbm, what) for f, dbm, what in SCENE if BAND[0] <= f <= BAND[1]]
    for f, dbm, what in wanted:
        hits = [(name, rf, lv) for name, found in seen.items() for rf, lv in found if abs(rf - f) < 0.3]
        good = [h for h in hits if abs(h[2] - dbm) < 1.5]
        out.append(Check(f"finds {what}", bool(good),
                         f"{good[0][1]:.1f} MHz, {good[0][2]:.1f} dBm, in {good[0][0]}" if good else
                         f"nothing within 1.5 dB of {dbm:.0f} dBm at {f} MHz"))
    ghosts = [(name, rf, lv) for name, found in seen.items() for rf, lv in found
              if all(abs(rf - f) > 0.3 for f, _, _ in wanted)]
    detail = "every line is a real signal" if not ghosts else "; ".join(
        f"{rf:.1f} MHz at {lv:.1f} dBm in {name}: {explain(p, rf)}" for name, rf, lv in ghosts[:3])
    out.append(Check("no ghosts", not ghosts, detail))
    return out, seen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan", type=Path)
    ap.add_argument("--spectrum", action="store_true", help="list every line the receiver reports")
    args = ap.parse_args(argv)
    p = Plan(args.plan)
    checks = review(p)
    sim, seen = simulate(p)
    for title, group in (("On paper", checks), ("Simulated receiver", sim)):
        print(title)
        for c in group:
            print(f"  {'pass' if c.ok else 'FAIL'}  {c.name}: {c.detail}")
    if args.spectrum:
        for name, found in seen.items():
            print(f"{name}: " + ", ".join(f"{rf:.1f} MHz {lv:.1f} dBm" for rf, lv in sorted(found)))
    bad = sum(not c.ok for c in checks + sim)
    print("the plan passes review" if not bad else f"{bad} point(s) to fix")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
