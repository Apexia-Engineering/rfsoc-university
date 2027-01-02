#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A model of converter tiles that start up at random, and of the procedure that lines them up.

    python3 mts_model.py                         12 power-ups, no MTS
    python3 mts_model.py --mts                   the same 12 boards-on, with MTS
    python3 mts_model.py --mts --target 104      and with the latency pinned
    python3 mts_model.py --mts --arrival 1660    PL SYSREF arriving where the flip-flop cannot decide
    python3 mts_model.py --mts --boots 500       only the statistics
    python3 mts_model.py --mts --sysref 8        a SYSREF that breaks the rules, in silence
    python3 mts_model.py --mts --sysref 4.9 --show-scan     and one that the scan notices

WHAT IS REAL AND WHAT IS INVENTED. The structure is real: dividers that start anywhere, a FIFO
between two clocks, SYSREF captured once on each side, a count and a position, a delay in whole
samples. It follows AMD PG269, XAPP1349 and the driver source xrfdc_mts.c. The numbers that AMD does
not publish are our choice and are marked ASSUMED. Use the model to learn what a fault looks like,
never to predict a board's numbers.

Time is counted in T1, one period of the converter's sample clock. For tile i after SYSREF edge e:

  a   the sample clock edge that catches the analog SYSREF
  b   where the tile starts a new word (its divider phase), 0 to W-1
  g   words the gearbox FIFO holds back (its pointers)
  s   the fabric clock edge that catches the PL SYSREF

      latency = (word of a) x W + lane + g x W - s x W  =  a - b + (g - s) x W
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

TILES = 4
NUM_DTC, REF_TARGET, MIN_GAP, DELAY_MAX = 128, 64, 5, 31  # from xrfdc_mts.c, Gen 3 values


@dataclass(frozen=True)
class Plan:
    name: str
    fs: float  # MSPS
    decim: int
    words: int  # samples per AXI4-Stream clock
    sysref: float  # MHz

    @property
    def w(self) -> int:
        """Sample clocks per AXI4-Stream clock."""
        return self.decim * self.words

    @property
    def t1(self) -> float:
        return 1e6 / self.fs  # ps

    @property
    def fabric(self) -> float:
        return self.fs / self.w  # MHz

    @property
    def period(self) -> float:
        return self.fs / self.sysref  # SYSREF period in T1


PLANS = {
    "open": Plan("open MTS design, ZCU208 and RFSoC 4x2", 4000.0, 1, 8, 5.0),
    "zcu216": Plan("open MTS design, ZCU216", 2000.0, 1, 4, 5.0),
    "base": Plan("RFSoC 4x2 base overlay rates", 4915.2, 2, 8, 7.68),
}


@dataclass
class Board:
    """One board. Everything here stays the same from power-up to power-up."""

    # ASSUMED: when the analog SYSREF reaches each tile's sampler, ps
    sysref_skew: tuple = (0.0, 18.0, 31.0, 47.0)
    tap_ps: float = 6.0  # ASSUMED: one step of the SYSREF delay line. AMD's log in XAPP1349 implies about 5.4.
    sampler_ps: float = 20.0  # ASSUMED: half the width of the early and late samplers
    sysref_jitter: float = 1.0  # rms, the most DS926 allows
    fifo_base: int = 10  # ASSUMED: words, the shortest gap the FIFO starts with
    fifo_spread: int = 3  # ASSUMED: it may start with 0, 1 or 2 more
    # PL side, ps from the capturing edge of a 500 MHz PL clock. 965 and 285 are PG269's example report.
    setup_ps: float = 965.0
    hold_ps: float = 285.0
    aperture_ps: float = -340.0  # ASSUMED: where inside that window this flip-flop really decides
    arrival_ps: float = 660.0  # the middle of the safe region: (285 + 1035) / 2
    boot_wander: float = 60.0  # ASSUMED: rms change of arrival between power-ups (temperature, supplies)
    edge_jitter: float = 3.0  # ASSUMED: rms, edge to edge


# ------------------------------------------------------------------ the SYSREF delay scan
def scan_flags(plan: Plan, board: Board, tile: int, rng, edges: int = 10) -> np.ndarray:
    """Early and late flags for all 128 codes, as the driver would read them.

    Three samplers look at SYSREF a little before, at, and a little after each sample clock edge. If
    the early one disagrees with the middle one, bit 0 is set; if the late one does, bit 1. Ten SYSREF
    edges are watched per code, so jitter can set both. So can a SYSREF that is not a whole number of
    sample clocks long: each of its edges then meets the sample clock at another place."""
    code = np.arange(NUM_DTC)[:, None]
    edge = code * edges + np.arange(edges)
    t = board.sysref_skew[tile] + code * board.tap_ps + np.round(edge * plan.period % 1, 9) * plan.t1
    t = t + rng.normal(0, board.sysref_jitter, (NUM_DTC, edges))
    x = (t + plan.t1 / 2) % plan.t1 - plan.t1 / 2  # distance from the nearest sample clock edge
    early = (x > -board.sampler_ps) & (x <= 0)
    late = (x > 0) & (x <= board.sampler_ps)
    return (early.any(axis=1) * 1 + late.any(axis=1) * 2).astype(np.uint8)


def windows(flags) -> list[int]:
    """The middle of every clean run of codes, found the way XRFdc_MTS_Dtc_Calc finds it."""
    codes, last = [], -1
    for i, f in enumerate([*flags, 1]):
        if f:
            if i - last > MIN_GAP:
                codes.append(last + (i - last) // 2)
            last = i
    return codes


def pick_codes(flags: dict[int, np.ndarray], ref: int) -> dict[int, int]:
    """Reference tile: nearest to 64. Every other tile: the code that keeps all codes closest together.

    -1 means that the tile has no window, and the driver then adds 128 to its return code."""
    out = {ref: min(windows(flags[ref]), key=lambda c: abs(REF_TARGET - c), default=-1)}
    for t in sorted(flags):
        if t == ref:
            continue
        good = [c for c in out.values() if c != -1]
        lo, hi = min(good, default=NUM_DTC), max(good, default=0)
        best, best_range = -1, NUM_DTC
        for c in windows(flags[t]):
            r = hi - lo
            if c < lo:
                r = hi - c
            if c > hi:
                r = c - lo
            if r <= best_range:
                best, best_range = c, r
        out[t] = best
    return out


def scan_text(flags, picked: int = -1, target: int = -1) -> str:
    """The driver's picture of a scan: * is the code it picked, # the code it aimed for."""
    s = [str(int(f)) for f in flags]
    if 0 <= target < NUM_DTC:
        s[target] = "#"
    if 0 <= picked < NUM_DTC:
        s[picked] = "*"
    return "".join(s)


# ------------------------------------------------------------------ power-ups
@dataclass
class Result:
    plan: Plan
    skew: np.ndarray  # boots x tiles, samples, tile i relative to tile 0, positive = late
    total: np.ndarray  # boots, T1 from the analog SYSREF edge to the fabric clock that carries it
    latency: np.ndarray  # boots x tiles, what the driver reports
    offset: np.ndarray  # boots x tiles, delay added, in samples after decimation
    count: np.ndarray
    loc: np.ndarray
    status: np.ndarray  # boots, the driver's return code: 16 (delay over), 32 (target low), 128 (no window) added up
    codes: dict = field(default_factory=dict)
    flags: dict = field(default_factory=dict)

    @property
    def aligned(self) -> np.ndarray:
        return (self.skew == 0).all(axis=1)


def power_ups(plan: Plan, board: Board | None = None, boots: int = 12, mts: bool = True, target: int = -1,
              tiles: int = TILES, ref: int = 0, seed: int = 1, scan: bool = True) -> Result:
    """Start the board `boots` times and report where every tile's samples land."""
    board = board or Board()
    rng = np.random.default_rng(seed)
    w, t1, period = plan.w, plan.t1, plan.period
    fabric_ps = w * t1
    g = board.fifo_base + rng.integers(0, board.fifo_spread, (boots, tiles))
    b_start = rng.integers(0, w, (boots, tiles))
    wander = rng.normal(0, board.boot_wander, boots)

    flags = {i: scan_flags(plan, board, i, rng) for i in range(tiles)}
    codes = pick_codes(flags, ref) if scan else {i: 0 for i in range(tiles)}
    # Without a window the driver programs nothing, so the delay stays where the scan ended, at 127.
    dly = np.array([board.sysref_skew[i] + (c if (c := codes[i]) >= 0 else NUM_DTC - 1) * board.tap_ps for i in range(tiles)])

    def analog(edge):
        """Sample clock edge that catches SYSREF number `edge` in every tile."""
        t = edge * period * t1 + dly + rng.normal(0, board.sysref_jitter, (boots, tiles))
        return np.ceil(t / t1).astype(int)

    def digital(edge):
        """Fabric clock edge that catches PL SYSREF number `edge`. One flip-flop serves every tile."""
        t = edge * period * t1 + board.arrival_ps + wander[:, None] + rng.normal(0, board.edge_jitter, edge.shape)
        return np.floor((t - board.aperture_ps) / fabric_ps).astype(int)

    if not mts:
        # Sample number on lane 0 when the capture is triggered: b - g W. A bigger number is newer.
        first = b_start - g * w
        rest = np.zeros((boots, tiles), int)
        return Result(plan, -(first - first[:, :1]) / plan.decim, -first[:, 0], rest, rest, rest, rest, rest[:, 0])

    # Clock divider reset: a SYSREF edge restarts each tile's word. The driver does one tile after the
    # other, so each tile uses a different edge. With a legal SYSREF every edge gives the same answer.
    later = np.cumsum(np.random.default_rng([seed, 201]).integers(1, 64, (2, boots, tiles)), axis=2)
    e0 = rng.integers(0, 4096, (boots, 1)) + later[0]
    b = analog(e0) % w
    # ASSUMED: each tile's marker belongs to a different SYSREF edge too, because the driver reads the
    # tiles one after another. AMD does not say whether the ADCs' markers are all frozen at one edge.
    e = rng.integers(0, 4096, (boots, 1)) + later[1]
    a = analog(e)
    word, lane = np.divmod(a - b, w)
    count = (word + g - digital(e)).astype(int)
    loc = lane // plan.decim
    lat = count * w + loc * plan.decim
    lat, offset, status = correct(lat, plan, target)
    status = status + (128 if -1 in codes.values() else 0)
    # Where the samples really are, judged at one later SYSREF edge common to all.
    late = np.ones((boots, tiles), int) * 9001
    truth = analog(late) - b + g * w + offset * plan.decim
    skew = (truth - truth[:, :1]) - (analog(late) - analog(late)[:, :1])
    a_edge = np.round(late * period).astype(int)
    total = truth[:, 0] - a_edge[:, 0]
    return Result(plan, skew / plan.decim, total, lat, offset, count, loc, status, codes, flags)


def correct(lat: np.ndarray, plan: Plan, target: int = -1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """XRFdc_MTS_Latency: fold by a SYSREF period where that helps, aim, and turn the rest into delay."""
    lat = lat.copy()
    p = int(plan.period)
    aim = lat[:, :1] if target < 0 else np.full((lat.shape[0], 1), target)
    diff = aim - lat
    moved = np.where(diff > 0, lat + p, lat - p)
    lat = np.where(np.abs(diff) > np.abs(aim - moved), moved, lat)
    top = np.maximum(lat.max(axis=1, keepdims=True), 0)
    goal = top if target < 0 else np.maximum(top, target)
    d = plan.decim
    q, r = np.divmod(np.maximum(goal - lat, 0), d)
    want = q + (r > d // 2)
    offset = np.minimum(want, DELAY_MAX)
    status = 16 * (want > DELAY_MAX).any(axis=1) + 32 * ((target >= 0) & (target < top[:, 0]))
    return lat + offset * d, offset, status


def loopback(plan: Plan, board: Board | None = None, boots: int = 12, dac_target: int = 120, adc_target: int = 104,
             seed: int = 1) -> np.ndarray:
    """Delays of one DAC tile, one ADC tile and the loop through both, with both latencies pinned, in T1.

    Columns: DAC, from a fabric clock edge to the output sample; ADC, from a sample to the fabric clock
    edge that carries it; and the two together. Edges are counted from the analog SYSREF, so the first
    two columns are what an outside observer would see. Cables and the converters' own fixed delays are
    left out. The DAC works the other way round from the ADC: PL SYSREF tags a word, and the tile
    counts until it comes out."""
    board = board or Board()
    rng = np.random.default_rng(seed)
    w, fabric_ps = plan.w, plan.w * plan.t1
    late = np.floor((board.arrival_ps + rng.normal(0, board.boot_wander, boots) - board.aperture_ps) / fabric_ps).astype(int)
    dac = dac_target - late * w  # the tagged word leaves on target, so a late tag means earlier data leaves there
    adc = adc_target + late * w
    return np.column_stack([dac, adc, dac + adc])


# ------------------------------------------------------------------ what you would capture
def capture(result: Result, boot: int, freqs_mhz, n: int = 4096, snr_db: float = 50.0, seed: int = 7,
            cable_ps=None) -> np.ndarray:
    """What each tile's first channel records when they all hear the same tones."""
    plan = result.plan
    rng = np.random.default_rng([seed, boot])
    f = np.asarray(freqs_mhz, float)
    fs = plan.fs / plan.decim
    phase = rng.uniform(0, 2 * np.pi, f.size)
    amp = 0.9 / f.size
    out = []
    for i, k in enumerate(result.skew[boot]):
        tau = k / fs + (0.0 if cable_ps is None else cable_ps[i] * 1e-6)
        t = np.arange(n) / fs - tau
        y = amp * np.cos(2 * np.pi * f[:, None] * t + phase[:, None]).sum(axis=0)
        out.append(y + rng.normal(0, amp / np.sqrt(2) / 10 ** (snr_db / 20), n))
    return np.array(out)


# ------------------------------------------------------------------ printing
def table(r: Result) -> None:
    n = r.skew.shape[1]
    ps = r.plan.t1 * r.plan.decim
    print("boot   skew against tile 0, samples" + " " * (8 * n - 27) + "largest, ps    total latency, T1")
    for i, (row, tot, st) in enumerate(zip(r.skew, r.total, r.status)):
        note = f"   driver status {st}" if st else ""
        print(f"{i + 1:4d}   " + "".join(f"{f'{v:+g}':>8}" for v in row) + f"   {np.ptp(row) * ps:10.1f}    {tot:8d}{note}")


def statistics(r: Result) -> None:
    boots = len(r.skew)
    ok = int(r.aligned.sum())
    print(f"aligned on {ok} of {boots} power-ups ({100 * ok / boots:.1f} %)")
    for i in range(1, r.skew.shape[1]):
        c = Counter(r.skew[:, i].tolist())
        top = "  ".join(f"{k:+g}: {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1])[:6])
        print(f"  tile {i} against tile 0, samples: {top}" + (f"  and {len(c) - 6} more values" if len(c) > 6 else ""))
    c = Counter(r.total.tolist())
    print("  total latency, T1: " + "  ".join(f"{k}: {v}" for k, v in sorted(c.items())[:8]) + ("  ..." if len(c) > 8 else ""))
    bad = Counter(int(v) for v in r.status if v)
    for k, v in sorted(bad.items()):
        names = [n for bit, n in ((16, "DELAY_OVER"), (32, "TARGET_LOW"), (128, "DTC_INVALID")) if k & bit]
        print(f"  driver status {k} ({' + '.join(names)}) on {v} power-ups")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", choices=PLANS, default="open")
    ap.add_argument("--boots", type=int, default=12)
    ap.add_argument("--mts", action="store_true", help="run the synchronization after each power-up")
    ap.add_argument("--target", type=int, default=-1, help="target latency in T1 (-1: let the driver choose)")
    ap.add_argument("--arrival", type=float, help="when PL SYSREF reaches its flip-flop, ps after the clock edge")
    ap.add_argument("--sysref", type=float, help="SYSREF frequency, MHz, legal or not")
    ap.add_argument("--no-scan", action="store_true", help="skip the SYSREF delay scan and use code 0")
    ap.add_argument("--loopback", action="store_true", help="delays of a DAC, an ADC and the loop, latencies pinned")
    ap.add_argument("--show-scan", action="store_true", help="print the delay scans")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    plan, board = PLANS[a.plan], Board()
    if a.sysref:
        plan = Plan(plan.name, plan.fs, plan.decim, plan.words, a.sysref)
    if a.arrival is not None:
        board.arrival_ps = a.arrival
    if a.loopback:
        print(f"SIMULATED {plan.name}: targets pinned, PL SYSREF arrives at {board.arrival_ps:g} ps")
        print("boot   DAC, T1   ADC, T1   DAC + ADC, T1")
        for i, (d, c, both) in enumerate(loopback(plan, board, a.boots, seed=a.seed)):
            print(f"{i + 1:4d}{d:10d}{c:10d}{both:12d}")
        return 0
    r = power_ups(plan, board, a.boots, a.mts, a.target, seed=a.seed, scan=not a.no_scan)
    print(f"SIMULATED {plan.name}: {plan.fs:g} MSPS, T1 {plan.t1:.2f} ps, {plan.w} T1 per fabric clock of {plan.fabric:g} MHz")
    print(f"SYSREF {plan.sysref:g} MHz = {plan.period:g} T1. MTS {'on' if a.mts else 'off'}")
    if a.show_scan:
        ref = r.codes[0]
        for i in sorted(r.flags):
            print(f"ADC{i}: {scan_text(r.flags[i], r.codes[i], REF_TARGET if i == 0 else ref)}")
    if a.boots <= 40:
        table(r)
    statistics(r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
