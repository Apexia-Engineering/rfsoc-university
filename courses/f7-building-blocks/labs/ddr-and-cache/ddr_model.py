#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How much of a DDR4 bus can you really use? A small timing model of the DRAM itself.

    python3 ddr_model.py            efficiency of six access patterns
    python3 ddr_model.py --size 16  the same with 16 Gb chips, which take longer to refresh

Every request is one burst of eight transfers: 64 bytes on a 64-bit bus, 4 clocks of data. The
model keeps the rules that cost time: opening and closing rows, the gap between bursts to the same
bank group, the turn of the bus between reads and writes, at most four row openings per tFAW, and
refresh. It looks ahead like a real controller, opening rows early for the next few requests, but
it never reorders data. A real controller does, and has latencies and limits of its own.
"""
from __future__ import annotations

import argparse
import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Ddr4:
    """DDR4-2400 timing in clocks of 0.833 ns. Speed-bin values are from the RFSoC 4x2's PS DDR
    settings (CL 16, CWL 12, tRCD 16, tRP 16, tRC 45.32 ns); the rest are JEDEC JESD79-4 values."""

    groups: int = 4  # 4 bank groups in x8 chips, 2 in x16 chips
    banks: int = 4  # per group
    cl: int = 16
    cwl: int = 12
    rcd: int = 16
    rp: int = 16
    ras: int = 39  # 32 ns
    rc: int = 55  # 45.32 ns
    ccd_s: int = 4  # bursts to different bank groups
    ccd_l: int = 6  # bursts to the same bank group
    rrd_s: int = 4
    rrd_l: int = 6
    faw: int = 26  # 21 ns for 1 KB pages (x8); 30 ns, 36 clocks, for 2 KB pages (x16)
    wtr_s: int = 3
    wtr_l: int = 9
    wr: int = 18
    rtp: int = 9
    rfc: int = 420  # 350 ns for 8 Gb chips, 550 ns for 16 Gb
    refi: int = 9360  # 7.8 us


Request = tuple[bool, int, int, int]  # (write, group, bank, row)


def efficiency(reqs: list[Request], t: Ddr4 = Ddr4(), look_ahead: int = 16) -> float:
    """Share of the data bus that carries data while `reqs` are served in order."""
    open_row: dict[tuple[int, int], int] = {}
    act_at: dict[tuple[int, int], int] = {}
    free_at: dict[tuple[int, int], int] = {}  # when the bank may be closed
    acts: list[int] = []
    cas: list[int] = []
    last_act_group: dict[int, int] = {}
    next_ref, last = t.refi, None
    for i, (write, g, b, row) in enumerate(reqs):
        key = (g, b)
        earliest = cas[i - look_ahead] if i >= look_ahead else 0
        # Refresh: everything stops for tRFC, and every row has to be opened again afterwards.
        if cas and cas[-1] >= next_ref:
            resume = cas[-1] + t.rp + t.rfc
            open_row.clear()
            act_at = {k: -10_000 for k in act_at}
            free_at = {k: resume - t.rp for k in free_at}
            earliest = max(earliest, resume)
            next_ref += t.refi
        ready = earliest
        if open_row.get(key) != row:
            a = earliest
            if key in open_row:
                close = max(earliest, free_at.get(key, 0), act_at.get(key, -10_000) + t.ras)
                a = close + t.rp
            else:
                a = max(a, free_at.get(key, -t.rp) + t.rp)
            a = max(a, act_at.get(key, -10_000) + t.rc)
            if acts:
                a = max(a, acts[-1] + t.rrd_s, last_act_group.get(g, -10_000) + t.rrd_l)
            if len(acts) >= 4:
                a = max(a, acts[-4] + t.faw)
            acts.append(a)
            last_act_group[g] = a
            open_row[key], act_at[key] = row, a
            ready = a + t.rcd
        c = ready
        if last is not None:
            lw, lg, lc = last
            gap = t.ccd_l if lg == g else t.ccd_s
            if lw and not write:
                gap = t.cwl + 4 + (t.wtr_l if lg == g else t.wtr_s)
            elif write and not lw:
                gap = t.cl - t.cwl + 4 + 2
            c = max(c, lc + gap)
        cas.append(c)
        last = (write, g, c)
        free_at[key] = max(free_at.get(key, 0), c + (t.cwl + 4 + t.wr if write else t.rtp))
    # Leave out the start, when the first rows open.
    skip = min(len(cas) // 10, 1000)
    return (len(cas) - 1 - skip) * 4 / (cas[-1] - cas[skip])


# ---------------------------------------------------------------- access patterns
def sequential(n: int, t: Ddr4, write: bool = False, interleave: bool = True) -> list[Request]:
    """Addresses in order. With interleave, the lowest address bits pick the bank group, then the
    bank, so neighbours never wait for each other. Without, a whole row comes from one bank."""
    out, cols = [], 128  # 128 bursts of 64 bytes in an 8 KB row across the 64-bit bus
    for i in range(n):
        if interleave:
            g, b, row = i % t.groups, i // t.groups % t.banks, i // (t.groups * t.banks * cols)
        else:
            r = i // cols
            b, g, row = r % t.banks, r // t.banks % t.groups, r // (t.groups * t.banks)
        out.append((write, g, b, row))
    return out


def mixed(n: int, t: Ddr4, run: int) -> list[Request]:
    """`run` sequential reads, then `run` sequential writes, in rows that are already open. So the
    price is that of turning the bus round, and little else."""
    rd, wr = sequential(n // 2, t), sequential(n // 2, t, write=True)
    out: list[Request] = []
    for i in range(0, n // 2, run):
        out += rd[i : i + run] + wr[i : i + run]
    return out


def scattered(n: int, t: Ddr4, run: int = 2, seed: int = 11) -> list[Request]:
    """Random rows in random banks, `run` reads then `run` writes."""
    rng = random.Random(seed)
    return [(i // run % 2 == 1, rng.randrange(t.groups), rng.randrange(t.banks), rng.randrange(1 << 15)) for i in range(n)]


def patterns(t: Ddr4, n: int = 40_000) -> list[tuple[str, float]]:
    return [
        ("read in order", efficiency(sequential(n, t), t)),
        ("write in order", efficiency(sequential(n, t, write=True), t)),
        ("read in order, one bank at a time", efficiency(sequential(n, t, interleave=False), t)),
        ("64 reads, 64 writes", efficiency(mixed(n, t, 64), t)),
        ("4 reads, 4 writes", efficiency(mixed(n, t, 4), t)),
        ("random, 2 reads, 2 writes", efficiency(scattered(n, t), t)),
    ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=int, choices=(4, 8, 16), default=8, help="chip size in Gb, which sets tRFC")
    args = ap.parse_args()
    t = Ddr4(rfc=math.ceil({4: 260, 8: 350, 16: 550}[args.size] / (2000 / 2400)))
    peak = 2400 * 8
    print(f"DDR4-2400, 64 bits: {peak} MB/s on the pins; refresh alone takes {100 * t.rfc / t.refi:.1f} %")
    for name, e in patterns(t):
        print(f"{name:<36} {100 * e:5.1f} %  {e * peak:6.0f} MB/s")


if __name__ == "__main__":
    main()
