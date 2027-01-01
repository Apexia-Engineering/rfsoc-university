#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S7 smoke test: one tone into every RF-ADC channel, then ask whether the levels make sense.

    python3 all_channels.py --simulate                 a healthy pretend board
    python3 all_channels.py --simulate one-leg         the same with a fault (--help lists them)
    python3 all_channels.py --board --tiles 224 225 --save a.json     the ZCU208 you are logged into, as root
    python3 all_channels.py --links a.json b.json      separate each ADC's gain from each DAC's
    python3 all_channels.py --table levels.csv         levels read from AMD's evaluation tool

The spectrum code is the S4 smoke test's, so the two labs read a tone the same way.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass, field

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "..", "s4-pynq-bringup", "labs", "smoke-test"))
import smoke_test as st  # noqa: E402

TONE_HZ = 1000e6
SNR_HEARD_DB = 30.0           # below this in a 4096-sample capture, the tone did not really arrive
HEARD_DBFS = -60.0            # a level this low is a noise bin or a leak, whatever the tool calls its SNR
NORMAL_DB = 1.5               # same source, same kind of path: channels agree to about this
CHECK_DB = 4.0
ONE_LEG_DB = (-7.5, -4.5)     # half the voltage is -6.02 dB
OVERLOAD_DB = (-16.5, -13.5)  # DS926: after an overload the ADC sets 15 dB of attenuation by itself
TOO_EQUAL_DB = 0.02           # real channels never match this well
FULL_SCALE = 0.999


@dataclass
class Channel:
    name: str
    level_db: float
    snr_db: float | None = None
    path: str = ""                  # channels are compared only with others on the same kind of path
    state: str = "data"             # data, zeros or stuck
    clipped: bool = False
    samples: np.ndarray | None = field(default=None, repr=False)

    @property
    def heard(self) -> bool:
        return (self.state == "data" and self.level_db >= HEARD_DBFS
                and (self.snr_db is None or self.snr_db >= SNR_HEARD_DB))


def look(name: str, samples: np.ndarray, tone_hz: float = TONE_HZ, path: str = "", fc: float = st.FC) -> Channel:
    """What one capture says about one channel."""
    x = np.asarray(samples)
    if not np.any(x):
        return Channel(name, -240.0, 0.0, path, "zeros", samples=x)
    if np.all(x == x[0]):
        return Channel(name, -240.0, 0.0, path, "stuck", samples=x)
    m = st.measure(x, tone_hz, fc=fc)
    clipped = max(np.abs(x.real).max(), np.abs(x.imag).max()) >= FULL_SCALE
    return Channel(name, m.level_db, m.snr_db, path, clipped=bool(clipped), samples=x)


def judge(channels: list[Channel]) -> tuple[list[tuple[Channel, str, str]], list[str]]:
    """A verdict and a reason for each channel, and the problems that concern several at once."""
    rows, problems = [], []
    for path in dict.fromkeys(c.path for c in channels):
        group = [c for c in channels if c.path == path]
        levels = sorted(c.level_db for c in group if c.heard and not c.clipped)
        # Most faults lower a level, so with only two channels the louder one is the better reference.
        ref = None if not levels else levels[-1] if len(levels) == 2 else float(np.median(levels))
        for c in group:
            rows.append((c, *_one(c, ref)))
        if len(levels) >= 3 and levels[-1] - levels[0] < TOO_EQUAL_DB:
            problems.append(f"{len(levels)} channels agree to {levels[-1] - levels[0]:.4f} dB: you are probably "
                            "reading one channel several times")
    same: dict[bytes, list[str]] = {}
    for c in channels:
        if c.state == "data" and c.samples is not None:
            same.setdefault(c.samples.tobytes(), []).append(c.name)
    problems += [", ".join(names) + " returned identical samples: one buffer, read more than once"
                 for names in same.values() if len(names) > 1]
    rows.sort(key=lambda r: channels.index(r[0]))
    return rows, problems


def _one(c: Channel, ref: float | None) -> tuple[str, str]:
    if c.state == "zeros":
        return "wrong", "every sample is zero: the tile is not running, or the input's DC level is out of range"
    if c.state == "stuck":
        return "wrong", "every sample is the same number: the data path is stuck"
    if c.clipped:
        return "wrong", "samples at full scale: clipping, add attenuation"
    if not c.heard:
        return "wrong", "noise only: the ADC works, but the tone does not reach it"
    d = c.level_db - ref
    if abs(d) <= NORMAL_DB:
        return "normal", ""
    if ONE_LEG_DB[0] <= d <= ONE_LEG_DB[1]:
        return "wrong", f"{d:+.1f} dB: about half the voltage, so one lead of the pair is probably open"
    if OVERLOAD_DB[0] <= d <= OVERLOAD_DB[1]:
        return "wrong", f"{d:+.1f} dB: the ADC sets 15 dB itself after an overload and keeps it; reload the overlay"
    if abs(d) <= CHECK_DB:
        return "check", f"{d:+.1f} dB from the others: loose connector, or a different path"
    return "wrong", f"{d:+.1f} dB from the others: wrong balun band, bad cable or wrong port"


def report(channels: list[Channel], title: str) -> tuple[str, bool]:
    rows, problems = judge(channels)
    lines = [title]
    for c, verdict, why in rows:
        snr = f"SNR {c.snr_db:5.1f} dB" if c.snr_db is not None else ""
        level = f"{c.level_db:7.2f} dBFS" if c.state == "data" else "     no data"
        lines.append(f"  {c.name:14s} {c.path:8s} {level}  {snr:13s}  {verdict:6s} {why}".rstrip())
    heard = [c.level_db for c in channels if c.heard]
    if len(heard) > 1:
        spread = max(heard) - min(heard)
        lines.append(f"  spread of the channels that hear the tone: {spread:.{2 if spread >= TOO_EQUAL_DB else 4}f} dB")
    lines += [f"problem: {p}" for p in problems]
    good = not problems and all(v == "normal" for _, v, _ in rows)
    bad = [c.name for c, v, _ in rows if v != "normal"]
    lines.append("PASS: every channel hears the tone at a sensible level" if good else
                 "FAIL: look at " + (", ".join(bad) if bad else "the problem above"))
    return "\n".join(lines), good


# ---------------------------------------------------------------- whose fault is it, the DAC's or the ADC's?

def solve_links(links: list[dict]) -> tuple[dict[str, float], dict[str, float], float]:
    """Split measured levels into one gain per DAC and one per ADC.

    Each link says level = dac + adc. Moving the same amount from every DAC to every ADC changes
    nothing, so the ADC gains are set to average zero. Returns (dacs, adcs, rms error in dB).
    """
    dacs = sorted({x["dac"] for x in links})
    adcs = sorted({x["adc"] for x in links})
    # Gains can only be compared between ADCs that a chain of shared DACs connects.
    seen, todo = set(), [adcs[0]]
    while todo:
        a = todo.pop()
        seen.add(a)
        via = {x["dac"] for x in links if x["adc"] == a}
        todo += [x["adc"] for x in links if x["dac"] in via and x["adc"] not in seen]
    if seen != set(adcs):
        raise ValueError("no shared DAC connects " + ", ".join(sorted(seen)) + " to "
                         + ", ".join(sorted(set(adcs) - seen)) + ": swap two cables and measure again")
    m = np.zeros((len(links) + 1, len(dacs) + len(adcs)))
    y = np.zeros(len(links) + 1)
    for i, x in enumerate(links):
        m[i, dacs.index(x["dac"])] = m[i, len(dacs) + adcs.index(x["adc"])] = 1
        y[i] = x["level_db"]
    m[-1, len(dacs):] = 1                                 # the ADC gains sum to zero
    g = np.linalg.lstsq(m, y, rcond=None)[0]
    err = float(np.sqrt(np.mean((m[:-1] @ g - y[:-1]) ** 2)))
    return dict(zip(dacs, g)), dict(zip(adcs, g[len(dacs):])), err


# ---------------------------------------------------------------- where samples come from

FAULTS = {
    "healthy": "nothing wrong",
    "one-leg": "one lead of a differential pair is not connected",
    "open": "a channel with no cable",
    "zeros": "a tile that gives no data",
    "wrong-band": "one channel goes through the wrong balun",
    "overload": "one ADC still holds the 15 dB it set itself after an overload",
    "one-channel": "the code reads the same ADC every time",
    "stale": "the code returns the same buffer every time",
    "hot": "one channel gets 20 dB too much",
}
OFFSETS = [0.0, 0.45, -0.38, 0.12, -0.22, 0.31, -0.51, 0.08]    # invented: a believable set of differences
NSD_DBFS_HZ = -152.5        # DS926, dual tile on its own PLL: between -154 at 240 MHz and -151 at 1.9 GHz
COMPLEX_DB = 20 * np.log10(0.5)     # making complex samples halves the tone and the noise alike (PG269, mixer)


def simulate(fault: str = "healthy", n_ch: int = 4, level_db: float = -10.5, n: int = st.N, seed: int = 7) -> list[Channel]:
    """Pretend captures from a ZCU208. Nothing here is a measurement of real hardware.

    level_db is the level in the complex capture. The noise is the ADC's alone: no DAC noise, no spurs.
    """
    if fault not in FAULTS:
        raise ValueError(f"unknown fault '{fault}'")
    rng = np.random.default_rng(seed)
    sigma = np.sqrt(10 ** ((NSD_DBFS_HZ + COMPLEX_DB) / 10) * st.FS / 2)       # noise in each of I and Q
    t = np.arange(n) / st.FS

    def capture(offset_db: float, silent: bool = False) -> np.ndarray:
        x = sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        if not silent:
            x = x + 10 ** ((level_db + offset_db) / 20) * np.exp(2j * np.pi * ((TONE_HZ - st.FC) * t + rng.random()))
        x = np.clip(x.real, -1, 1 - 2 ** -15) + 1j * np.clip(x.imag, -1, 1 - 2 ** -15)
        return np.round(x * 2 ** 15) / 2 ** 15

    out, first = [], None
    for i in range(n_ch):
        bad = i == n_ch // 2
        extra = {"one-leg": 20 * np.log10(0.5), "wrong-band": -12.0, "overload": -15.0, "hot": 20.0}.get(fault, 0.0) if bad else 0.0
        if fault in ("one-channel", "stale"):
            x = capture(OFFSETS[0]) if fault == "one-channel" or first is None else first
        else:
            x = capture(OFFSETS[i % len(OFFSETS)] + extra, silent=bad and fault == "open")
        if bad and fault == "zeros":
            x = np.zeros(n, dtype=complex)
        first = x if first is None else first
        name = f"ADC {224 + i} ch 0" if n_ch <= 4 else f"ADC {224 + i // 2} ch {2 * (i % 2)}"
        out.append(look(name, x))
    return out


def run_board(save: str | None = None, gain: float = 0.5) -> tuple[list[Channel], list[dict]]:
    """One DAC at a time at the same frequency, every ADC the base overlay has. Needs PYNQ and root."""
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    base.init_rf_clks()
    tx, rx = base.radio.transmitter.channel, base.radio.receiver.channel
    fc = abs(rx[0].adc_block.MixerSettings["Freq"]) * 1e6
    st.check_band(fc)                                     # the ZCU216's base overlay runs at other rates
    names = [f"ADC {d['Tile']} ch {2 * d['Block']}" for d in base.radio.receiver.get_channel_description().values()]
    dacs = [f"DAC {d['Tile']}" for d in base.radio.transmitter.get_channel_description().values()]
    best: dict[str, Channel] = {}
    links = []
    try:
        for dac, ch in zip(dacs, tx):
            for other in tx:
                other.control.enable = False
            ch.dac_block.MixerSettings["Freq"] = TONE_HZ / 1e6
            ch.control.gain = gain
            ch.control.enable = True
            rx[0].transfer(st.N)                          # one throwaway capture so the setting has settled
            for name, r in zip(names, rx):
                c = look(name, r.transfer(st.N), fc=fc)
                if name not in best or c.level_db > best[name].level_db:
                    best[name] = c
                if c.heard:
                    links.append({"dac": dac, "adc": name, "level_db": round(c.level_db, 3)})
    finally:
        for ch in tx:
            ch.control.enable = False
    if save:
        with open(save, "w") as f:
            json.dump(links, f, indent=1)
    return [best[n] for n in names], links


def only(channels: list[Channel], tiles: list[int] | None) -> list[Channel]:
    """The channels of the tiles you cabled, or all of them."""
    return channels if not tiles else [c for c in channels if int(c.name.split()[1]) in tiles]


def read_table(path: str) -> list[Channel]:
    """A CSV with the columns channel, level_dbfs and, if you have them, snr_db and path.

    Rows with no level yet are left out, so you can fill levels-zcu216.csv in as you go.
    """
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f, skipinitialspace=True))
    if not rows or not {"channel", "level_dbfs"} <= set(rows[0]):
        raise ValueError(f"{path}: the first line must name the columns channel and level_dbfs")
    return [Channel(r["channel"].strip(), float(r["level_dbfs"]), float(r["snr_db"]) if r.get("snr_db") else None,
                    (r.get("path") or "").strip()) for r in rows if (r["level_dbfs"] or "").strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="faults:\n" + "\n".join(f"  {k:12s} {v}" for k, v in FAULTS.items()))
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--simulate", nargs="?", const="healthy", choices=sorted(FAULTS), metavar="FAULT")
    how.add_argument("--board", action="store_true", help="measure the ZCU208 this runs on")
    how.add_argument("--links", nargs="+", metavar="FILE", help="runs saved with --board --save")
    how.add_argument("--table", metavar="CSV", help="levels from the evaluation tool")
    ap.add_argument("--save", metavar="FILE", help="with --board: keep the DAC to ADC levels")
    ap.add_argument("--tiles", type=int, nargs="+", metavar="TILE", help="with --board: the ADC tiles you cabled, such as 224 225")
    ap.add_argument("--channels", type=int, default=4, help="with --simulate: 4 or 8 (default 4)")
    a = ap.parse_args(argv)
    try:
        return run(a)
    except ValueError as err:
        print(f"error: {err}")
        return 1


def run(a: argparse.Namespace) -> int:
    if a.links:
        links = [x for p in a.links for x in json.load(open(p))]
        dacs, adcs, err = solve_links(links)
        print("gain of each ADC, relative to their average")
        print("\n".join(f"  {k:12s} {v:+.2f} dB" for k, v in adcs.items()))
        print("level from each DAC\n" + "\n".join(f"  {k:12s} {v:.2f} dBFS" for k, v in dacs.items()))
        print(f"the model fits the {len(links)} measurements to {err:.2f} dB rms")
        return 0
    if a.simulate:
        text, good = report(simulate(a.simulate, a.channels), f"SIMULATED ({FAULTS[a.simulate]}): no board was used.")
    elif a.table:
        table = read_table(a.table)
        if not table:
            print(f"{a.table} has no levels in it yet")
            return 1
        text, good = report(table, f"levels from {os.path.basename(a.table)}: {len(table)} channels")
    else:
        channels, links = run_board(a.save)
        text, good = report(only(channels, a.tiles), f"S7 smoke test  tone {TONE_HZ / 1e6:g} MHz  N {st.N}")
        text += "\n" + "\n".join(f"  {x['dac']} -> {x['adc']}  {x['level_db']:.2f} dBFS" for x in links)
    print(text)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
