#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small scheduler that does what high-level synthesis does to a loop, slowly enough to watch.

    python3 sched.py energy                     the kernel of module 1 at 307.2 MHz
    python3 sched.py energy --clock 100         the same loop with time to spare
    python3 sched.py window --ports 1           a memory with one port instead of two
    python3 sched.py dot --taps 16 --banks 4    an array split into 4 memories
    python3 sched.py feedback                   a loop that waits for its own result
    python3 sched.py energy --show 4            how the first 4 iterations overlap
    python3 sched.py dot --sweep                the price of each II
    python3 sched.py --list                     every kernel

It knows three things about an operation: which memory port it needs, how many clocks pass
before its result is ready, and how many nanoseconds of logic it has if it is ready within the
clock. The numbers in OPS are round ones chosen for the course. The tool has real ones for
your part and speed grade, so its depths differ. The reasons for an II do not.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, field

# kind: (clocks until the result is ready, ns of logic before or after the register)
#   0 clocks: pure logic. Several such operations can share a clock if their delays fit.
#   1 or more: the result comes out of a register, and the next operation starts after it.
OPS = {
    "load": (1, 1.0),    # memory read: address in one clock, data in the next
    "store": (1, 0.0),   # memory write: a read one clock later sees it
    "mul": (2, 0.3),     # a multiplier in a DSP slice with its inner registers on
    "add": (0, 0.9),     # an integer adder, about 32 bits
    "fadd": (4, 0.3),    # a floating-point adder
    "cmp": (0, 0.5),     # a comparison or a small multiplexer
    "read": (1, 0.3),    # take one value from a stream
    "write": (1, 0.0),   # put one value on a stream
}


@dataclass
class Op:
    name: str
    kind: str
    inputs: list[tuple[str, int]]   # (operation, how many iterations ago)
    memory: str = ""                # loads and stores: which array
    width: int = 32                 # bits of the result
    output: bool = False            # the outside world sees it


@dataclass
class Loop:
    name: str
    about: str
    trip: int
    ops: list[Op] = field(default_factory=list)

    def add(self, name: str, kind: str, *inputs: str | tuple[str, int], memory: str = "", width: int = 32, output: bool = False) -> str:
        pairs = [(i, 0) if isinstance(i, str) else i for i in inputs]
        self.ops.append(Op(name, kind, pairs, memory, width, output))
        return name


@dataclass
class Result:
    ii: int
    ii_ports: int                     # what the busiest memory alone allows
    ii_loop: int                      # what the dependences alone allow
    start: dict[str, tuple[int, float]]   # operation: (clock, ns into the clock)
    depth: int                        # clocks for one iteration
    latency: int                      # clocks for the whole loop
    multipliers: int
    adders: int
    registers: int                    # bits that wait between clocks, outside the memories and multipliers
    clock_ns: float
    usable_ns: float


def live(loop: Loop) -> list[Op]:
    """The operations whose result can reach an output. A compiler removes the others."""
    by = {o.name: o for o in loop.ops}
    keep, todo = set(), [o.name for o in loop.ops if o.output or o.kind in ("store", "write")]
    while todo:
        n = todo.pop()
        if n not in keep:
            keep.add(n)
            todo += [i for i, _ in by[n].inputs]
    return [o for o in loop.ops if o.name in keep]


def place(ops: list[Op], ii: int, usable: float, ports: dict[str, int], pipelined: bool) -> dict[str, tuple[int, float]] | None:
    """Give every operation the earliest clock that all its rules allow, or None if this II cannot work.

    With II clocks for each iteration a multiplier can do II products, so first try the fewest that could
    do the work, and take more only if that cannot be scheduled. That is the binding step. A loop that is
    not pipelined gets all it can use: HLS goes for speed first."""
    n = sum(o.kind == "mul" for o in ops)
    if not pipelined:
        return try_place(ops, ii, usable, {**ports, MUL: n}, False)
    return try_place(ops, ii, usable, {**ports, MUL: math.ceil(n / ii)}, pipelined) or try_place(ops, ii, usable, {**ports, MUL: n}, pipelined)


MUL = "the multipliers"


def try_place(ops: list[Op], ii: int, usable: float, limit: dict[str, int], pipelined: bool) -> dict[str, tuple[int, float]] | None:
    earliest = {o.name: (0, 0.0) for o in ops}
    for _ in range(4 * len(ops) + 4):
        start, busy = {}, {}
        for o in ops:
            at = earliest[o.name]
            for i, ago in o.inputs:
                if ago == 0:
                    at = max(at, ready(ops, start, i))
            cycle, ns = at
            clocks, delay = OPS[o.kind]
            if clocks == 0 and ns + delay > usable:      # does not fit in what is left of this clock
                cycle, ns = cycle + 1, 0.0
                if delay > usable:
                    raise ValueError(f"'{o.name}' needs {delay} ns and a clock has only {usable:.2f} ns to use")
            if clocks:
                ns = 0.0 if ns == 0.0 else ns            # its inputs are registered where it starts
            needs = MUL if o.kind == "mul" else o.memory
            if needs:
                for _ in range(ii):                      # every II clocks the same unit is wanted again
                    slot = (needs, cycle % ii if pipelined else cycle)
                    if busy.get(slot, 0) < limit[needs]:
                        break
                    cycle, ns = cycle + 1, 0.0
                else:
                    return None
                busy[slot] = busy.get(slot, 0) + 1
            start[o.name] = (cycle, ns)
        # Now the values that come from earlier iterations.
        moved = False
        for o in ops:
            for i, ago in o.inputs:
                if ago:
                    c, ns = ready(ops, start, i)
                    need = (c - ii * ago, ns)
                    clocks, delay = OPS[o.kind]
                    if clocks == 0 and ns + delay > usable:
                        need = (need[0] + 1, 0.0)
                    if start[o.name] < need:
                        earliest[o.name] = max(earliest[o.name], need)
                        moved = True
        if not moved:
            return start
    return None


def ready(ops: list[Op], start: dict[str, tuple[int, float]], name: str) -> tuple[int, float]:
    """(clock, ns) at which the result of `name` can be used."""
    o = next(x for x in ops if x.name == name)
    c, ns = start[name]
    clocks, delay = OPS[o.kind]
    return (c + clocks, delay) if clocks else (c, ns + delay)


def schedule(loop: Loop, clock_mhz: float = 307.2, uncertainty: float = 27.0, ports: int = 2,
             pipelined: bool = True, target_ii: int = 1) -> Result:
    ops = live(loop)
    period = 1000 / clock_mhz
    usable = period * (1 - uncertainty / 100)
    if not ops:
        return Result(1, 1, 1, {}, 0, 0, 0, 0, 0, period, usable)  # an II of 1 costs nothing if nothing is left
    memories = {o.memory for o in ops if o.memory}
    limit = {m: ports for m in memories}
    uses = {m: sum(o.memory == m for o in ops) for m in memories}
    ii_ports = max((math.ceil(uses[m] / limit[m]) for m in memories), default=1)
    many = {m: 10**6 for m in memories}

    def smallest(p: dict[str, int], first: int) -> tuple[int, dict]:
        for ii in range(first, 400):
            got = place(ops, ii, usable, p, True)
            if got is not None:
                return ii, got
        raise RuntimeError("no schedule found")

    ii_loop, _ = smallest(many, 1)
    if pipelined:
        ii, start = smallest(limit, max(target_ii, ii_ports, ii_loop))
    else:
        start = place(ops, 10**6, usable, limit, False)
    depth = max(start[o.name][0] + max(OPS[o.kind][0], 1) for o in ops)
    if not pipelined:
        ii = depth
    share = ii if pipelined else 10**9
    muls = [start[o.name][0] for o in ops if o.kind == "mul"]
    adds = [o for o in ops if o.kind in ("add", "fadd")]
    def units(cycles: list[int]) -> int:
        slots: dict[int, int] = {}
        for c in cycles:
            slots[c % share] = slots.get(c % share, 0) + 1
        return max(slots.values(), default=0)
    regs = 0
    for o in ops:
        c, _ = ready(ops, start, o.name)
        users = [start[u.name][0] + ago * ii for u in ops for i, ago in u.inputs if i == o.name]
        # A value that waits W clocks while a new one arrives every II needs W / II copies, rounded up.
        regs += o.width * math.ceil(max(0, max(users, default=c) - c) / ii)
    return Result(ii, ii_ports, ii_loop, start, depth, (loop.trip - 1) * ii + depth, units(muls), units([start[o.name][0] for o in adds]),
                  regs, period, usable)


# ---------------------------------------------------------------- the kernels
def energy(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("energy", "sum += i[n]*i[n] + q[n]*q[n], the kernel of module 1", 1024)
    k.add("i[n]", "load", memory="i_in", width=16)
    k.add("q[n]", "load", memory="q_in", width=16)
    k.add("i*i", "mul", "i[n]", "i[n]")
    k.add("q*q", "mul", "q[n]", "q[n]")
    k.add("i*i + q*q", "add", "i*i", "q*q")
    k.add("sum", "add", "i*i + q*q", ("sum", 1), width=42, output=True)
    return k


def forgotten(_: argparse.Namespace | None = None) -> Loop:
    k = energy()
    k.name, k.about = "forgotten", "the energy loop, with the sum written to an argument passed by value"
    for o in k.ops:
        o.output = False
    return k


def window(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("window", "sum += mem[i] + mem[i-1] + mem[i-2] (UG1399, Array Accesses and Performance)", 126)
    for j in range(3):
        k.add(f"mem[i-{j}]" if j else "mem[i]", "load", memory="mem")
    k.add("a", "add", "mem[i]", "mem[i-1]")
    k.add("b", "add", "a", "mem[i-2]")
    k.add("sum", "add", "b", ("sum", 1), output=True)
    return k


def window_fixed(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("window2", "the same sum, but two registers remember mem[i-1] and mem[i-2]", 126)
    k.add("mem[i]", "load", memory="mem")
    k.add("a", "add", "mem[i]", ("mem[i]", 1))
    k.add("b", "add", "a", ("mem[i]", 2))
    k.add("sum", "add", "b", ("sum", 1), output=True)
    return k


def feedback(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("feedback", "r = mem[i]; mem[i+1] = r*a (UG1399, Managing Pipeline Dependencies)", 255)
    k.add("r = mem[i]", "load", ("mem[i+1] =", 1), memory="mem")
    k.add("r * a", "mul", "r = mem[i]")
    k.add("mem[i+1] =", "store", "r * a", memory="mem")
    return k


def feedback_late(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("feedback2", "mem[i+1] = r*a; r = mem[i], the other order (UG1399, same page)", 255)
    k.add("r * a", "mul", ("r = mem[i]", 1))
    k.add("mem[i+1] =", "store", "r * a", memory="mem")
    k.add("r = mem[i]", "load", ("mem[i+1] =", 1), memory="mem")
    return k


def histogram(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("histogram", "count[x[n]] += 1, where two samples in a row may want the same bin", 4096)
    k.add("x[n]", "load", memory="x", width=8)
    k.add("count[b]", "load", "x[n]", ("count[b] =", 1), memory="count", width=13)
    k.add("+ 1", "add", "count[b]", width=13)
    k.add("count[b] =", "store", "+ 1", memory="count")
    return k


def floats(_: argparse.Namespace | None = None) -> Loop:
    k = Loop("floats", "sum += x[n] in floating point", 1024)
    k.add("x[n]", "load", memory="x")
    k.add("sum", "fadd", "x[n]", ("sum", 1), output=True)
    return k


def dot(a: argparse.Namespace | None = None) -> Loop:
    taps, banks = (a.taps, a.banks) if a else (16, 1)
    k = Loop("dot", f"y[n] = sum of x[n-k]*h[k] over {taps} taps, the inner loop unrolled, x in {banks} memor{'y' if banks == 1 else 'ies'}", 1024)
    terms = []
    for j in range(taps):
        # Cyclic partitioning: neighbours go to different memories. h[k] is a constant.
        k.add(f"x[n-{j}]", "load", memory=f"x bank {j % banks}", width=16)
        terms.append(k.add(f"p{j}", "mul", f"x[n-{j}]"))
    n = 0
    while len(terms) > 1:                                        # a balanced tree of adders
        terms = [k.add(f"s{(n := n + 1)}", "add", *terms[j:j + 2]) if j + 1 < len(terms) else terms[j] for j in range(0, len(terms), 2)]
    k.add("y[n] =", "store", terms[0], memory="y")
    return k


KERNELS = {"energy": energy, "forgotten": forgotten, "window": window, "window2": window_fixed, "feedback": feedback,
           "feedback2": feedback_late, "floats": floats, "histogram": histogram, "dot": dot}


# ---------------------------------------------------------------- printing
def table(loop: Loop, res: Result) -> str:
    ops = live(loop)
    wide = max(9, *(len(o.name) for o in ops))
    rows = ["  ".join([f"{'operation':<{wide}}", "kind ", *(f"{c:>3}" for c in range(res.depth))])]
    for o in ops:
        c, _ = res.start[o.name]
        n = max(OPS[o.kind][0], 1)
        rows.append("  ".join([f"{o.name:<{wide}}", f"{o.kind:<5}", *("###" if c <= x < c + n else "  ." for x in range(res.depth))]).rstrip())
    return "\n".join(rows)


def overlap(res: Result, iterations: int) -> str:
    total = (iterations - 1) * res.ii + res.depth
    rows = ["clock        " + " ".join(f"{c:>2}" for c in range(total))]
    for i in range(iterations):
        first = i * res.ii
        rows.append(f"iteration {i:<2} " + " ".join(f"{c - first:>2}" if first <= c < first + res.depth else " ." for c in range(total)))
    return "\n".join(rows)


def report(loop: Loop, res: Result, show: int = 0) -> str:
    lines = [f"{loop.name}: {loop.about}", f"clock {res.clock_ns:.3f} ns, of which {res.usable_ns:.3f} ns may hold logic"]
    lines += ["", table(loop, res), ""] if res.start else [""]
    if show and res.start:
        lines += [overlap(res, show), ""]
    lines += [
        f"II the memory ports allow       {res.ii_ports}",
        f"II the loop's own results allow {res.ii_loop}",
        f"II                              {res.ii}",
        f"clocks for one iteration        {res.depth}",
        "clocks for the loop             " + (f"({loop.trip} - 1) x {res.ii} + {res.depth} = {res.latency}, or {res.latency * res.clock_ns / 1000:.3f} us" if res.start else "0"),
        f"iterations per second           {1000 / res.clock_ns / res.ii:.1f} million",
        f"operations in one iteration     {len(res.start)}",
        f"multipliers {res.multipliers}, adders {res.adders}, values waiting between clocks {res.registers} bits",
    ]
    return "\n".join(lines)


def sweep(a: argparse.Namespace) -> str:
    """dot with more and more memories: what each extra one buys, and what it makes you pay."""
    rows = [f"{a.taps} taps, {a.ports} ports for each memory, {a.clock} MHz", "memories   II   Msamples/s   multipliers   clocks for one result"]
    banks = 1
    while banks <= a.taps:
        a.banks = banks
        r = schedule(dot(a), a.clock, a.uncertainty, a.ports)
        rows.append(f"{banks:>8}  {r.ii:>3}   {1000 / r.clock_ns / r.ii:>10.1f}   {r.multipliers:>11}   {r.depth:>21}")
        banks *= 2
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel", nargs="?", choices=sorted(KERNELS))
    ap.add_argument("--list", action="store_true", help="name every kernel and stop")
    ap.add_argument("--clock", type=float, default=307.2, help="MHz (default 307.2)")
    ap.add_argument("--uncertainty", type=float, default=27, help="per cent of the clock kept for routing (default 27, as in Vitis HLS)")
    ap.add_argument("--ports", type=int, default=2, help="ports of each memory (default 2)")
    ap.add_argument("--banks", type=int, default=1, help="dot: split x into this many memories")
    ap.add_argument("--taps", type=int, default=16, help="dot: how many taps")
    ap.add_argument("--ii", type=int, default=1, help="ask for this II (default 1)")
    ap.add_argument("--no-pipeline", action="store_true", help="finish each iteration before the next one starts")
    ap.add_argument("--show", type=int, default=0, metavar="N", help="draw how the first N iterations overlap")
    ap.add_argument("--sweep", action="store_true", help="dot: try 1, 2, 4 ... memories and compare")
    a = ap.parse_args(argv)
    if a.sweep:
        print(sweep(a))
        return 0
    if a.list or not a.kernel:
        for name, make in KERNELS.items():
            print(f"{name:<10} {make(a).about}")
        return 0
    loop = KERNELS[a.kernel](a)
    try:
        res = schedule(loop, a.clock, a.uncertainty, a.ports, not a.no_pipeline, a.ii)
    except ValueError as error:
        print(error)
        return 1
    print(report(loop, res, a.show))
    return 0


if __name__ == "__main__":
    sys.exit(main())
