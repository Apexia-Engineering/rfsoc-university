# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small static timing analyzer for the F6 labs.

It reads the netlist Yosys writes (JSON, mapped to UltraScale+ cells) and a
constraints file, walks every path from register to register, and reports the
slack with the same arithmetic Vivado documents in UG906:

    arrival  = launch edge + source clock delay + clock to Q + logic + nets
    required = capture edge + destination clock delay - uncertainty - setup
    slack    = required - arrival

WHAT IT IS NOT. The delays below are round teaching numbers, not AMD's speed
files, and nothing is placed or routed. A design that passes here can fail in
Vivado, and the other way round. Use it to learn how slack is built and which
change moves it, then read the real report.

    python sta.py netlist.json constraints.xdc                 the summary
    python sta.py netlist.json constraints.xdc --paths 2       and the 2 worst paths
    python sta.py netlist.json constraints.xdc --util          and the cells used
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import xdc


@dataclass
class Model:
    """Delays in nanoseconds. One LUT and its wire cost about a third of a nanosecond.

    That is the middle of the range AMD's UG949 implies when it calls 500 ps
    "1 or 2 logic levels". The memory and DSP numbers are the -1 speed grade
    figures in DS926. Everything else is chosen to be round and plausible.
    """

    clk2q: float = 0.08
    setup: float = 0.03            # D pin
    setup_ce: float = 0.05         # clock enable pin
    setup_r: float = 0.07          # set or reset pin
    hold: float = 0.05
    lut: float = 0.12
    mux: float = 0.06              # MUXF7, MUXF8
    carry_in: float = 0.10         # from a LUT into the carry chain
    carry: float = 0.02            # along the chain, per carry cell
    carry_out: float = 0.06        # from the chain to a sum bit
    srl2q: float = 0.35
    lutram: float = 0.15
    bram2q: float = 1.11           # DS926 TRCKO_DO, -1, no output register
    bram2q_reg: float = 0.30       # DS926 TRCKO_DO_REG, -1
    dsp2q: float = 0.30
    macro_setup: float = 0.30      # into a memory or a DSP slice
    net: float = 0.20              # a wire to one load
    net_fanout: float = 0.01       # and for each further load
    net_max: float = 0.80
    net_local: float = 0.02        # inside one CLB: LUT to carry, LUT to mux
    min_scale: float = 0.45        # fast corner: shortest delay as a share of the longest
    skew: float = -0.05            # destination clock minus source clock
    uncertainty: float = 0.035     # UG835: TSJ 0.071 ns, halved

    def wire(self, fanout: int) -> float:
        return min(self.net + self.net_fanout * max(fanout - 1, 0), self.net_max)


FF = {"FDRE", "FDSE", "FDCE", "FDPE", "FDRE_1", "FDSE_1", "FDCE_1", "FDPE_1"}
LATCH = {"LDCE", "LDPE"}
LUT = {"INV", "LUT1", "LUT2", "LUT3", "LUT4", "LUT5", "LUT6", "LUT6_2"}
MUX = {"MUXF7", "MUXF8", "MUXF9"}
CARRY = {"CARRY4", "CARRY8"}
BUF = {"BUFG", "BUFGCE", "BUFGCTRL", "IBUF", "OBUF", "IBUFG", "IBUFDS"}
SRL = {"SRL16", "SRL16E", "SRLC16E", "SRLC32E"}
LUTRAM = re.compile(r"RAM(32|64|128|256|512)[XM]")
BRAM = re.compile(r"RAMB(18|36)E2|URAM288")
DSP = {"DSP48E2"}
TIMED_MACRO_CLOCKS = ("CLK", "CLKARDCLK", "CLKBWRCLK", "WCLK", "C", "G")


@dataclass
class Clock:
    name: str
    period: float
    master: str | None = None
    line: int = 0

    @property
    def key(self) -> Fraction:
        return Fraction(self.period).limit_denominator(1_000_000)


@dataclass
class Path_:
    """One timing check at one endpoint."""

    slack: float
    launch: str
    capture: str
    start: str
    end: str
    requirement: float
    arrival: float
    setup: float
    uncertainty: float
    skew: float
    logic: float
    route: float
    levels: Counter
    steps: list = field(default_factory=list)
    exception: str = ""

    @property
    def delay(self) -> float:
        return self.logic + self.route


class Netlist:
    """A flattened module from Yosys's JSON."""

    def __init__(self, path: str | Path, top: str | None = None):
        mods = json.loads(Path(path).read_text(encoding="utf-8"))["modules"]
        if top is None:
            tops = [n for n, m in mods.items() if int(str(m.get("attributes", {}).get("top", "0")), 2)]
            top = tops[0] if tops else next(n for n, m in mods.items() if m["cells"])
        self.top, m = top, mods[top]
        self.ports = {n: (p["direction"], p["bits"]) for n, p in m["ports"].items()}
        self.cells = {n: c for n, c in m["cells"].items()}
        self._names(m)
        self.loads: dict[int, list] = defaultdict(list)
        self.driver: dict[int, tuple] = {}
        for n, c in self.cells.items():
            for pin, bits in c["connections"].items():
                out = c.get("port_directions", {}).get(pin) == "output"
                for i, b in enumerate(bits):
                    if isinstance(b, str):
                        continue                  # a constant
                    if out:
                        self.driver[b] = (n, pin, i)
                    else:
                        self.loads[b].append((n, pin, i))
        self.port_of: dict[int, str] = {}
        for n, (d, bits) in self.ports.items():
            for i, b in enumerate(bits):
                if isinstance(b, int):
                    name = f"{n}[{i}]" if len(bits) > 1 else n
                    if d == "input":
                        self.port_of[b] = name
        self.labels = self._cell_labels()

    def _names(self, m: dict) -> None:
        """One readable name for each net bit: a register's own signal name first."""
        best: dict[int, tuple] = {}
        for n, info in m["netnames"].items():
            if info.get("hide_name"):
                continue
            temp = bool(re.fullmatch(r"n\d+_[a-z]\w*", n))      # names GHDL makes up
            port = n in self.ports
            for i, b in enumerate(info["bits"]):
                if not isinstance(b, int):
                    continue
                label = f"{n}[{i + info.get('offset', 0)}]" if len(info["bits"]) > 1 else n
                rank = (temp, port, n.count("."), len(n), n)
                if b not in best or rank < best[b][0]:
                    best[b] = (rank, label.replace(".", "/"))
        self.net = {b: v[1] for b, v in best.items()}

    def _cell_labels(self) -> dict[str, str]:
        out, seen = {}, Counter()
        for n, c in self.cells.items():
            q = None
            for pin in ("Q", "O", "P", "DOUTADOUT", "DOADO", "DO"):
                bits = c["connections"].get(pin)
                if bits and isinstance(bits[0], int):
                    q = self.net.get(bits[0])
                    break
            if c["type"] in FF | LATCH and q:
                base, _, idx = q.partition("[")
                label = f"{base}_reg[{idx}" if idx else f"{base}_reg"
            elif q:
                label = f"{q}_{c['type']}"
            else:
                label = c["type"].lower()
                seen[label] += 1
                label = f"{label}_{seen[label]}"
            out[n] = label
        return out

    def count(self) -> Counter:
        return Counter(c["type"] for c in self.cells.values())

    def utilization(self) -> dict[str, int]:
        """Cells in the groups Vivado's utilization report uses."""
        c = self.count()
        pick = lambda test: sum(v for k, v in c.items() if test(k))   # noqa: E731
        return {
            "LUT as logic": pick(lambda k: k in LUT),
            "LUT as shift register": pick(lambda k: k in SRL),
            "LUT as memory": sum(v * (4 if "X1D" in k or "M" in k[3:] else 1) for k, v in c.items() if LUTRAM.match(k)),
            "Registers": pick(lambda k: k in FF),
            "Latches": pick(lambda k: k in LATCH),
            "Carry cells": pick(lambda k: k in CARRY),
            "Block RAM": pick(lambda k: k.startswith("RAMB")),
            "UltraRAM": pick(lambda k: k.startswith("URAM")),
            "DSP slices": pick(lambda k: k in DSP),
        }

    def control_sets(self) -> set:
        """Distinct (clock, enable, reset) groups among the registers."""
        out = set()
        for c in self.cells.values():
            if c["type"] in FF:
                con = c["connections"]
                rst = next((con[p][0] for p in ("R", "S", "CLR", "PRE") if p in con), "0")
                out.add((con["C"][0], con.get("CE", ["1"])[0], rst))
        return out

    def clock_nets(self) -> dict[int, int]:
        """Net bits that reach a register clock pin, with how many registers each drives."""
        n: Counter = Counter()
        for c in self.cells.values():
            if c["type"] in FF and isinstance(c["connections"]["C"][0], int):
                n[c["connections"]["C"][0]] += 1
        return dict(n)


class Timer:
    def __init__(self, netlist: Netlist, commands: list, model: Model | None = None):
        self.nl, self.cmds, self.m = netlist, commands, model or Model()
        self.warnings: list[str] = []
        self.clocks: dict[str, Clock] = {}
        self.clock_at: dict[int, str] = {}            # net bit -> clock name
        self.exceptions = [c for c in commands if c.name in
                           ("set_false_path", "set_max_delay", "set_min_delay", "set_multicycle_path")]
        self._define_clocks()
        self._io_delays()
        self._groups()
        self._arcs()

    # ------------------------------------------------------------ constraints
    def _net_targets(self, q: xdc.Query, cmd: xdc.Command) -> list[int]:
        nl, found = self.nl, []
        if q.kind in ("get_ports", "all_inputs", "all_outputs"):
            for n, (d, bits) in nl.ports.items():
                for i, b in enumerate(bits):
                    label = f"{n}[{i}]" if len(bits) > 1 else n
                    if isinstance(b, int) and (q.match(label) or q.match(n)):
                        found.append(b)
        elif q.kind == "get_nets":
            found = [b for b, n in nl.net.items() if q.match(n)]
        elif q.kind == "get_pins":
            for n, c in nl.cells.items():
                for pin, bits in c["connections"].items():
                    if c.get("port_directions", {}).get(pin) == "output" and q.match(f"{nl.labels[n]}/{pin}"):
                        found += [b for b in bits if isinstance(b, int)]
        if not found:
            self.warnings.append(f"line {cmd.line}: {q} matches nothing, so {cmd.name} has no effect there")
        return found

    def _define_clocks(self) -> None:
        for c in self.cmds:
            if c.name == "create_clock":
                period = c.opts.get("-period")
                if not isinstance(period, float) or period <= 0:
                    raise xdc.XdcError(f"line {c.line}: create_clock needs -period in ns")
                bits = [b for q in c.targets() for b in self._net_targets(q, c)]
                name = c.opts.get("-name") or (self.nl.net.get(bits[0]) if bits else None)
                if not name:
                    continue
                self.clocks[str(name)] = Clock(str(name), period, line=c.line)
                for b in bits:
                    self.clock_at[b] = str(name)
            elif c.name == "create_generated_clock":
                bits = [b for q in c.targets() for b in self._net_targets(q, c)]
                src = [b for b in self._net_targets(c.opts["-source"], c)] if isinstance(c.opts.get("-source"), xdc.Query) else []
                master = next((self.clock_at[self._root(b)] for b in src if self._root(b) in self.clock_at), None)
                if master is None:
                    self.warnings.append(f"line {c.line}: no master clock reaches the -source of this generated clock")
                    continue
                name = str(c.opts.get("-name") or self.nl.net.get(bits[0] if bits else -1, "gen"))
                mult = c.opts.get("-divide_by", 1.0) / c.opts.get("-multiply_by", 1.0)
                self.clocks[name] = Clock(name, self.clocks[master].period * mult, master, c.line)
                for b in bits:
                    self.clock_at[b] = name

    def _root(self, bit: int) -> int:
        """Follow a clock net back through buffers to where a clock is defined, or to its driver."""
        while bit not in self.clock_at and bit in self.nl.driver:
            cell, _, _ = self.nl.driver[bit]
            c = self.nl.cells[cell]
            if c["type"] not in BUF:
                break
            src = c["connections"].get("I", c["connections"].get("I0", ["x"]))[0]
            if not isinstance(src, int):
                break
            bit = src
        return bit

    def clock_of(self, bit) -> str | None:
        return self.clock_at.get(self._root(bit)) if isinstance(bit, int) else None

    def _io_delays(self) -> None:
        self.in_delay: dict[int, list] = defaultdict(list)
        self.out_delay: dict[int, list] = defaultdict(list)
        for c in self.cmds:
            if c.name not in ("set_input_delay", "set_output_delay"):
                continue
            clk = c.opts.get("-clock")
            clk = clk.patterns[0] if isinstance(clk, xdc.Query) else clk
            if clk not in self.clocks:
                self.warnings.append(f"line {c.line}: {c.name} names clock '{clk}', which does not exist")
                continue
            if c.line < self.clocks[clk].line:
                self.warnings.append(f"line {c.line}: {c.name} uses clock '{clk}' before line {self.clocks[clk].line} creates it, so it is ignored")
                continue
            value = next((a for a in c.args if isinstance(a, float)), None)
            if value is None:
                raise xdc.XdcError(f"line {c.line}: {c.name} needs a delay in ns")
            kinds = [k for k in ("max", "min") if c.opts.get(f"-{k}")] or ["max", "min"]
            table = self.in_delay if c.name == "set_input_delay" else self.out_delay
            for q in c.targets():
                for b in self._net_targets(q, c):
                    table[b].append((clk, {k: value for k in kinds}))

    def _groups(self) -> None:
        self.cut: set[frozenset] = set()
        for c in self.cmds:
            if c.name == "set_clock_groups":
                groups = []
                for g in c.opts.get("-group", []):
                    names = {n for n in self.clocks if g.match(n)} if isinstance(g, xdc.Query) else {str(g)} & set(self.clocks)
                    if not names:
                        self.warnings.append(f"line {c.line}: {g} matches no clock")
                    groups.append(names)
                for i, a in enumerate(groups):
                    for b in groups[i + 1:]:
                        self.cut |= {frozenset((x, y)) for x in a for y in b}
        self.user_unc: dict = {}
        for c in self.cmds:
            if c.name == "set_clock_uncertainty":
                v = next(a for a in c.args if isinstance(a, float))
                if c.opts.get("-hold") and not c.opts.get("-setup"):
                    continue
                names = [n for q in c.targets() for n in self.clocks if q.match(n)]
                for n in names:
                    self.user_unc[(n, n)] = v
                f, t = c.opts.get("-from"), c.opts.get("-to")
                if f and t:
                    for a in self.clocks:
                        for b in self.clocks:
                            if self._clk_match(f, a) and self._clk_match(t, b):
                                self.user_unc[(a, b)] = v

    @staticmethod
    def _clk_match(q, name: str) -> bool:
        return q.match(name) if isinstance(q, xdc.Query) else str(q) == name

    # ------------------------------------------------------------ the graph
    def _arcs(self) -> None:
        """Startpoints, endpoints and the combinational arcs between net bits."""
        nl, m = self.nl, self.m
        self.starts: list[tuple] = []      # (bit, clk or None, name, delay, clock net bit)
        self.ends: list[tuple] = []        # (bit, clk or None, name, setup, clock net bit)
        self.fan_in: dict[int, list] = defaultdict(list)    # out bit -> [(in bit, delay, cell type, label, local)]
        for n, c in nl.cells.items():
            t, con, lab = c["type"], c["connections"], nl.labels[n]
            par = c.get("parameters", {})
            if t in FF | LATCH:
                ck = con.get("C", con.get("G", ["x"]))[0]
                clk = self.clock_of(ck)
                if isinstance(con["Q"][0], int):
                    self.starts.append((con["Q"][0], clk, f"{lab}/C", m.clk2q, ck, t))
                for pin, su in (("D", m.setup), ("CE", m.setup_ce), ("R", m.setup_r), ("S", m.setup_r), ("CLR", m.setup_r), ("PRE", m.setup_r)):
                    if pin in con and isinstance(con[pin][0], int):
                        self.ends.append((con[pin][0], clk, f"{lab}/{pin}", su, ck))
            elif t in LUT or t in MUX:
                d = m.lut if t in LUT else m.mux
                for pin, bits in con.items():
                    if pin.startswith("O") or pin in ("LO",):
                        continue
                    for o in ("O", "O5", "O6"):
                        if o in con and isinstance(bits[0], int) and isinstance(con[o][0], int):
                            self.fan_in[con[o][0]].append((bits[0], d, t, lab, t in MUX))
            elif t in CARRY:
                width = len(con["CO"])
                for k in range(width):
                    for src, pin in [(con["CI"][0], "CI"), (con.get("CYINIT", ["0"])[0], "CYINIT")]:
                        if isinstance(src, int):
                            self._add(con["CO"][k], src, m.carry, t, lab, True)
                            self._add(con["O"][k], src, m.carry_out, t, lab, True)
                    for j in range(k + 1):
                        for pin in ("S", "DI"):
                            b = con[pin][j]
                            if isinstance(b, int):
                                self._add(con["CO"][k], b, m.carry_in, t, lab, True)
                                self._add(con["O"][k], b, m.carry_in, t, lab, True)
            elif t in BUF:
                src = con.get("I", con.get("I0", ["x"]))[0]
                if isinstance(src, int) and isinstance(con["O"][0], int):
                    self._add(con["O"][0], src, 0.0, t, lab, True)
            else:
                self._macro(n, c, lab, par)
        for bit, name in nl.port_of.items():
            if bit in self.clock_at:
                continue
            for clk, v in self.in_delay.get(bit) or [(None, {})]:
                if clk is None or "max" in v:
                    self.starts.append((bit, clk, name, v.get("max", 0.0), None, "port"))
        for n, (d, bits) in nl.ports.items():
            if d != "output":
                continue
            for i, b in enumerate(bits):
                if isinstance(b, int):
                    label = f"{n}[{i}]" if len(bits) > 1 else n
                    for clk, v in self.out_delay.get(b) or [(None, {})]:
                        self.ends.append((b, clk, label, v.get("max", 0.0), None))

    def _add(self, out, src, delay, kind, label, local) -> None:
        if isinstance(out, int):
            self.fan_in[out].append((src, delay, kind, label, local))

    def _macro(self, n: str, c: dict, lab: str, par: dict) -> None:
        """Memories, shift registers and DSP slices: registered blocks with their own numbers."""
        m, t, con, dirs = self.m, c["type"], c["connections"], c.get("port_directions", {})
        ck = next((con[p][0] for p in TIMED_MACRO_CLOCKS if p in con and isinstance(con[p][0], int)), None)
        clk = self.clock_of(ck)
        if t in SRL:
            out = m.srl2q
        elif LUTRAM.match(t):
            out = None                                  # asynchronous read
        elif BRAM.match(t):
            reg = any(str(par.get(p, "0")).endswith("1") for p in ("DOA_REG", "DOB_REG", "OREG_A", "OREG_B"))
            out = m.bram2q_reg if reg else m.bram2q
        else:
            out = m.dsp2q
        for pin, bits in con.items():
            for i, b in enumerate(bits):
                if not isinstance(b, int) or b == ck:
                    continue
                label = f"{lab}/{pin}[{i}]" if len(bits) > 1 else f"{lab}/{pin}"
                if dirs.get(pin) == "output":
                    if out is not None:
                        self.starts.append((b, clk, label, out, ck, t))
                    else:
                        self.starts.append((b, clk, label, m.srl2q, ck, t))
                        for ap, ab in con.items():
                            if "ADDR" in ap or ap.startswith("A") or ap.startswith("DPRA"):
                                for a in ab:
                                    if isinstance(a, int):
                                        self._add(b, a, m.lutram, t, lab, False)
                elif pin not in TIMED_MACRO_CLOCKS:
                    self.ends.append((b, clk, label, m.macro_setup, ck))

    # ------------------------------------------------------------ exceptions
    def _hits(self, q, name: str, clk: str | None) -> bool:
        """Does a -from or -to query cover this startpoint or endpoint?"""
        if q is None:
            return True
        if not isinstance(q, xdc.Query):
            return str(q) in (name, clk)
        if q.kind == "get_clocks":
            return clk is not None and q.match(clk)
        if q.kind == "get_cells":
            return q.match(name.rsplit("/", 1)[0])
        if q.kind in ("all_inputs", "all_outputs"):
            return "/" not in name
        return q.match(name) or q.match(name.split("[")[0])

    def _requirement(self, a: str, b: str) -> tuple[float, float]:
        """(setup, hold) edge relationship in ns between rising edges of two clocks."""
        pa, pb = self.clocks[a].key, self.clocks[b].key
        if pa == pb:
            return float(pb), 0.0
        best, seen, k = None, set(), 0
        while k < 1000:                       # UG906: Vivado gives up after 1000 cycles too
            launch = k * pa
            phase = launch % pb
            if phase in seen:
                break
            seen.add(phase)
            gap = pb - phase
            best = gap if best is None or gap < best else best
            k += 1
        hold = max(float(-(ph % pb)) for ph in seen)      # worst same-edge relation
        return float(best), hold

    # ------------------------------------------------------------ analysis
    def _order(self) -> list[int]:
        """Output bits of combinational cells in topological order."""
        state, order = {}, []
        for root in list(self.fan_in):
            stack = [(root, iter(self.fan_in[root]))]
            if state.get(root):
                continue
            state[root] = 1
            while stack:
                bit, it = stack[-1]
                for src, *_ in it:
                    if src in self.fan_in and not state.get(src):
                        state[src] = 1
                        stack.append((src, iter(self.fan_in[src])))
                        break
                    if src in self.fan_in and state.get(src) == 1:
                        w = f"combinational loop through {self.nl.net.get(src, src)}"
                        if w not in self.warnings:
                            self.warnings.append(w)
                else:
                    state[bit] = 2
                    order.append(bit)
                    stack.pop()
        return order

    def analyze(self) -> "Timer":
        """Worst setup and hold slack at every endpoint."""
        m, nl = self.m, self.nl
        order = self._order()
        fan = {b: len(v) for b, v in nl.loads.items()}
        froms = [(i, e.opts.get("-from")) for i, e in enumerate(self.exceptions)]
        late: dict[int, dict] = defaultdict(dict)      # bit -> tag -> (arrival, previous bit, arc)
        early: dict[int, dict] = defaultdict(dict)
        for s in self.starts:
            bit, clk, name, d, _, kind = s
            tag = (clk, frozenset(i for i, q in froms if self._hits(q, name, clk)))
            if tag not in late[bit] or d > late[bit][tag][0]:
                late[bit][tag] = (d, None, s)
            dmin = d * m.min_scale if kind != "port" else d
            if tag not in early[bit] or dmin < early[bit][tag][0]:
                early[bit][tag] = (dmin, None, s)
        for out in order:
            for src, d, kind, lab, local in self.fan_in[out]:
                wire = m.net_local if local else m.wire(fan.get(src, 1))
                if kind in CARRY and src in nl.driver and nl.cells[nl.driver[src][0]]["type"] in CARRY:
                    wire = 0.0
                if kind in BUF:
                    wire = 0.0
                arc = (src, d, wire, kind, lab)
                for tag, (t, *_r) in late.get(src, {}).items():
                    if tag not in late[out] or t + d + wire > late[out][tag][0]:
                        late[out][tag] = (t + d + wire, src, arc)
                for tag, (t, *_r) in early.get(src, {}).items():
                    v = t + (d + wire) * m.min_scale
                    if tag not in early[out] or v < early[out][tag][0]:
                        early[out][tag] = (v, src, arc)
        self.late = late
        self.paths: list[Path_] = []
        self.hold: list[tuple] = []
        self.ignored = self.untimed = 0
        self.no_clock = {nl.labels[n] for n, c in nl.cells.items()
                         if c["type"] in FF | LATCH and self.clock_of(c["connections"].get("C", c["connections"].get("G", ["x"]))[0]) is None}
        unconstrained = set()
        for bit, clk, name, su, ck in self.ends:
            if bit not in late:
                continue
            best = None
            for tag, (arr, *_r) in late[bit].items():
                src_clk, fr = tag
                if clk is None or src_clk is None:
                    if "/" in name and clk is None:
                        unconstrained.add(name)
                    self.untimed += 1
                    continue
                if src_clk != clk and frozenset((src_clk, clk)) in self.cut:
                    self.ignored += 1
                    continue
                req, hold_req = self._requirement(src_clk, clk)
                sk, unc, note, skip = m.skew, m.uncertainty + self.user_unc.get((src_clk, clk), 0.0), "", False
                if ck is None or self._start_kind(bit, tag) == "port":
                    sk = 0.0
                mcp = None
                for i in fr:
                    e = self.exceptions[i]
                    if not self._hits(e.opts.get("-to"), name, clk) or (e.opts.get("-from") is None and e.opts.get("-to") is None):
                        continue
                    if e.name == "set_false_path":
                        skip = True
                    elif e.name == "set_max_delay":
                        req, note = e.args[0], f"set_max_delay {e.args[0]:g} ns"
                        if e.opts.get("-datapath_only"):
                            sk, unc, note = 0.0, 0.0, note + " -datapath_only"
                            hold_req = None
                    elif e.name == "set_multicycle_path" and mcp is None and not e.opts.get("-hold"):
                        mcp = e.args[0]
                        req += (mcp - 1) * self.clocks[clk].period
                        note = f"set_multicycle_path {mcp:g}"
                if skip:
                    self.ignored += 1
                    continue
                wire = m.wire(fan.get(bit, 1)) if ck is not None else 0.0
                arrival = arr + wire
                slack = req + sk - unc - su - arrival
                if best is None or slack < best[0]:
                    best = (slack, src_clk, tag, req, sk, unc, arrival, wire, note)
                if hold_req is not None and ck is not None and self._start_kind(bit, tag) != "port":
                    e_arr = early[bit][tag][0] + wire * m.min_scale
                    h_unc = 0.0 if src_clk == clk else unc
                    self.hold.append((e_arr - hold_req - m.hold - abs(m.skew) - h_unc, name, src_clk, clk))
            if best:
                self.paths.append(self._trace(bit, clk, name, su, best))
        self.unconstrained = sorted(unconstrained)
        self.paths.sort(key=lambda p: p.slack)
        self.hold.sort()
        self.no_input_delay = sorted(n for b, n in nl.port_of.items()
                                     if b not in self.clock_at and b not in self.in_delay and nl.loads.get(b)
                                     and not self._excepted(n, "-from") and not self._is_clock_port(b))
        self.no_output_delay = sorted(name for bit, clk, name, _, ck in self.ends
                                      if ck is None and "/" not in name and clk is None and not self._excepted(name, "-to"))
        return self

    def _is_clock_port(self, bit: int) -> bool:
        return all(pin in ("C", "I", "IB") and (self.nl.cells[c]["type"] in FF or self.nl.cells[c]["type"] in ("BUFG", "BUFGCE", "IBUFDS")) for c, pin, _ in self.nl.loads[bit])

    def _excepted(self, name: str, side: str) -> bool:
        return any(e.name == "set_false_path" and e.opts.get(side) is not None and self._hits(e.opts[side], name, None) for e in self.exceptions)

    def _start_kind(self, bit: int, tag) -> str:
        while True:
            _, prev, info = self.late[bit][tag]
            if prev is None:
                return info[5]
            bit = prev

    def _trace(self, bit: int, clk: str, name: str, su: float, best: tuple) -> Path_:
        slack, src_clk, tag, req, sk, unc, arrival, wire, note = best
        steps, b = [], bit
        logic = route = 0.0
        levels: Counter = Counter()
        while True:
            _, prev, arc = self.late[b][tag]
            if prev is None:
                start = arc
                break
            _, d, w, kind, lab = arc
            steps.append((kind, lab, d, self.nl.net.get(b, "")))
            steps.append(("net", f"fo={len(self.nl.loads.get(prev, [])) or 1}", w, self.nl.net.get(prev, "")))
            logic += d
            route += w
            if kind not in BUF:
                levels[kind] += 1
            b = prev
        steps.reverse()
        if start[5] != "port":
            logic += start[3]
        steps.insert(0, (start[5], start[2], start[3], self.nl.net.get(start[0], "")))
        if wire:
            steps.append(("net", f"fo={len(self.nl.loads.get(bit, [])) or 1}", wire, self.nl.net.get(bit, "")))
            route += wire
        return Path_(slack, src_clk, clk, start[2], name, req, arrival, su, unc, sk, logic, route, levels, steps, note)

    # ------------------------------------------------------------ numbers
    @property
    def wns(self) -> float | None:
        return self.paths[0].slack if self.paths else None

    @property
    def tns(self) -> float:
        return sum(p.slack for p in self.paths if p.slack < 0)

    @property
    def failing(self) -> int:
        return sum(1 for p in self.paths if p.slack < 0)

    @property
    def whs(self) -> float | None:
        return self.hold[0][0] if self.hold else None

    def fmax(self, clock: str) -> float | None:
        """Highest clock, in MHz, at which the worst path inside this clock still passes."""
        mine = [p for p in self.paths if p.launch == p.capture == clock and not p.exception]
        return 1000.0 / (self.clocks[clock].period - mine[0].slack) if mine else None

    def levels(self) -> Counter:
        """How many endpoints have 0, 1, 2... logic levels on their worst path."""
        return Counter(sum(p.levels.values()) for p in self.paths)

    # ------------------------------------------------------------ text
    def summary(self) -> str:
        f = lambda v: "     NA" if v is None else f"{v:7.3f}"     # noqa: E731
        ths = sum(h[0] for h in self.hold if h[0] < 0)
        out = [
            f"F6 timing summary for {self.nl.top} (teaching delays, not Vivado)",
            "",
            "  WNS(ns)  TNS(ns)  Failing  Endpoints   WHS(ns)  THS(ns)",
            f"  {f(self.wns)}  {self.tns:7.3f}  {self.failing:7d}  {len(self.paths):9d}   {f(self.whs)}  {ths:7.3f}",
            "",
            "  Clock            Period(ns)  Freq(MHz)   WNS(ns)  Fmax(MHz)",
        ]
        for c in self.clocks.values():
            mine = [p for p in self.paths if p.capture == c.name and p.launch == c.name]
            fm = self.fmax(c.name)
            out.append(f"  {c.name:15}  {c.period:10.3f}  {1000 / c.period:9.3f}   {f(mine[0].slack if mine else None)}  {'       NA' if fm is None else f'{fm:9.1f}'}")
        if not self.clocks:
            out.append("  (no clocks are defined)")
        pairs = defaultdict(list)
        for p in self.paths:
            if p.launch != p.capture:
                pairs[(p.launch, p.capture)].append(p)
        if pairs:
            out += ["", "  From clock       To clock         Requirement(ns)  WNS(ns)  Failing"]
            for (a, b), ps in pairs.items():
                out.append(f"  {a:15}  {b:15}  {ps[0].requirement:15.3f}  {f(ps[0].slack)}  {sum(p.slack < 0 for p in ps):7d}")
        out += [
            "", "  Checks",
            f"    registers with no clock            {len(self.no_clock):6d}",
            f"    endpoints with no requirement      {len(self.unconstrained):6d}",
            f"    inputs with no input delay         {len(self.no_input_delay):6d}",
            f"    outputs with no output delay       {len(self.no_output_delay):6d}",
            f"    paths ignored by your exceptions   {self.ignored:6d}",
        ]
        out += [f"  Warning: {w}" for w in self.warnings]
        return "\n".join(out)

    def path_report(self, p: Path_) -> str:
        share = 100 * p.logic / p.delay if p.delay else 0.0
        names = " ".join(f"{k}={v}" for k, v in sorted(p.levels.items()))
        lines = [
            f"Slack ({'MET' if p.slack >= 0 else 'VIOLATED'}): {p.slack:.3f} ns",
            f"  Source:       {p.start}  (clock {p.launch})",
            f"  Destination:  {p.end}  (clock {p.capture})",
            f"  Requirement:  {p.requirement:.3f} ns{'  by ' + p.exception if p.exception else ''}",
            f"  Data path:    {p.delay:.3f} ns  (logic {p.logic:.3f} ns, {share:.0f}%; route {p.route:.3f} ns, {100 - share:.0f}%)",
            f"  Logic levels: {sum(p.levels.values())}{'  (' + names + ')' if names else ''}",
            f"  Clock skew:   {p.skew:.3f} ns    Uncertainty: {p.uncertainty:.3f} ns    Setup: {p.setup:.3f} ns",
            "",
            "   Delay   Total   What",
        ]
        t = p.arrival - p.delay
        if abs(t) > 1e-9:
            lines.append(f"  {t:6.3f}  {t:6.3f}   input delay")
        for kind, what, d, net in p.steps:
            if kind == "port":
                lines.append(f"  {'':6}  {t:6.3f}   port {what}")
                continue
            t += d
            text = f"net {net or '(unnamed)'} ({what})" if kind == "net" else f"{kind} {what}"
            lines.append(f"  {d:6.3f}  {t:6.3f}   {text}")
        lines.append(f"  slack = {p.requirement:.3f} {p.skew:+.3f} - {p.uncertainty:.3f} - {p.setup:.3f} - {p.arrival:.3f} = {p.slack:.3f} ns")
        return "\n".join(lines)


# CLB LUTs, registers, block RAM, UltraRAM and DSP slices of the XCZU48DR (DS889).
ZU48DR = {"LUT": 425_280, "Registers": 850_560, "Block RAM": 1_080, "UltraRAM": 80, "DSP slices": 4_272}


def utilization_report(nl: Netlist) -> str:
    u = nl.utilization()
    luts = u["LUT as logic"] + u["LUT as shift register"] + u["LUT as memory"]
    rows = [("CLB LUTs", luts, ZU48DR["LUT"]), *[(f"  {k}", u[k], None) for k in ("LUT as logic", "LUT as shift register", "LUT as memory")],
            ("CLB registers", u["Registers"], ZU48DR["Registers"]), ("Latches", u["Latches"], None), ("Carry cells", u["Carry cells"], None),
            ("Block RAM", u["Block RAM"], ZU48DR["Block RAM"]), ("UltraRAM", u["UltraRAM"], ZU48DR["UltraRAM"]), ("DSP slices", u["DSP slices"], ZU48DR["DSP slices"])]
    out = [f"Cells used by {nl.top} (Yosys, not Vivado)", "", "  Resource                    Used  Of an XCZU48DR"]
    out += [f"  {n:26}{v:6d}{'' if cap is None else f'  {100 * v / cap:7.3f} %'}" for n, v, cap in rows]
    out.append(f"  Control sets              {len(nl.control_sets()):6d}")
    return "\n".join(out)


def load(netlist: str | Path, constraints: str | Path | None, model: Model | None = None) -> Timer:
    cmds = xdc.read(constraints) if constraints else []
    return Timer(Netlist(netlist), cmds, model).analyze()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist", help="JSON from Yosys")
    ap.add_argument("constraints", nargs="?", help="XDC file")
    ap.add_argument("--paths", type=int, default=0, help="print this many of the worst paths")
    ap.add_argument("--util", action="store_true", help="print the cells used")
    ap.add_argument("--levels", action="store_true", help="print how many endpoints have each number of logic levels")
    a = ap.parse_args()
    try:
        t = load(a.netlist, a.constraints)
    except xdc.XdcError as e:
        print(f"{a.constraints}: {e}")
        return 2
    if a.util:
        print(utilization_report(t.nl) + "\n")
    print(t.summary())
    if a.levels:
        print("\n  Logic levels   Endpoints\n" + "\n".join(f"  {k:12d}   {v:9d}" for k, v in sorted(t.levels().items())))
    for p in t.paths[: a.paths]:
        print("\n" + t.path_report(p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
