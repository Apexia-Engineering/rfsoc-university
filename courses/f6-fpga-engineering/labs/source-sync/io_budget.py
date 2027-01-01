#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""From another chip's data sheet to set_input_delay and set_output_delay, with the sums shown.

    python io_budget.py system-in  --period 10 --tco 1.5 5.0 --data-trace 0.5 0.6 --clk-to-chip 0.4 0.5 --clk-to-fpga 0.4 0.5
    python io_budget.py system-out --period 10 --tsu 2.0 --th 0.5 --data-trace 0.5 0.6 --clk-to-chip 0.4 0.5 --clk-to-fpga 0.4 0.5
    python io_budget.py ddr-in --period 4 --before 0.6 --after 0.6           valid around the clock edge
    python io_budget.py ddr-in --period 4 --skew 0.25                        changing with the clock edge

Pairs are minimum then maximum, in ns. The formulas are those of AMD's UG949,
"Defining Input Delays" and "Defining Output Delays".

WHAT THE SIGN MEANS. An input delay is how long AFTER the clock edge, as the FPGA's
clock pin sees it, the data pin changes. A chip that takes 5 ns to answer has an
input delay near +5, and the bigger it is the less time is left inside the FPGA.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass
class Delays:
    kind: str            # "input" or "output"
    hi: float            # -max, used by setup
    lo: float            # -min, used by hold
    requirement: float   # launch edge to capture edge for setup, ns
    steps: list[str]

    @property
    def left_inside(self) -> float:
        """The longest path the FPGA may have, clock skew and setup time included."""
        return self.requirement - self.hi

    @property
    def valid_window(self) -> float:
        """How long the data is steady at the pin, for an input."""
        return self.requirement - (self.hi - self.lo)


def system_in(period, tco, data, clk_chip, clk_fpga) -> Delays:
    hi = tco[1] + data[1] + clk_chip[1] - clk_fpga[0]
    lo = tco[0] + data[0] + clk_chip[0] - clk_fpga[1]
    return Delays("input", hi, lo, period, [
        f"max = Tco {tco[1]:g} + data trace {data[1]:g} + clock to chip {clk_chip[1]:g} - clock to FPGA {clk_fpga[0]:g} = {hi:.3f}",
        f"min = Tco {tco[0]:g} + data trace {data[0]:g} + clock to chip {clk_chip[0]:g} - clock to FPGA {clk_fpga[1]:g} = {lo:.3f}"])


def system_out(period, tsu, th, data, clk_chip, clk_fpga) -> Delays:
    hi = tsu + data[1] + clk_fpga[1] - clk_chip[0]
    lo = data[0] - th + clk_fpga[0] - clk_chip[1]
    return Delays("output", hi, lo, period, [
        f"max = setup {tsu:g} + data trace {data[1]:g} + clock to FPGA {clk_fpga[1]:g} - clock to chip {clk_chip[0]:g} = {hi:.3f}",
        f"min = data trace {data[0]:g} - hold {th:g} + clock to FPGA {clk_fpga[0]:g} - clock to chip {clk_chip[1]:g} = {lo:.3f}"])


def ddr_in_center(period, before, after) -> Delays:
    half = period / 2
    return Delays("input", half - before, after, half, [
        f"one bit lasts {half:g} ns, and setup is checked from one clock edge to the next, {half:g} ns later",
        f"max = {half:g} - valid before the edge {before:g} = {half - before:.3f}",
        f"min = valid after the edge {after:g} = {after:.3f}"])


def ddr_in_edge(period, skew) -> Delays:
    half = period / 2
    return Delays("input", skew, -skew, half, [
        f"one bit lasts {half:g} ns; data changes within {skew:g} ns of the clock edge that launched it",
        f"max = +{skew:g}, min = -{skew:g}"])


def xdc(d: Delays, clock: str, port: str, ddr: bool) -> str:
    cmd = f"set_{d.kind}_delay -clock [get_clocks {clock}]"
    lines = [f"{cmd} -max {d.hi:.3f} [get_ports {port}]", f"{cmd} -min {d.lo:.3f} [get_ports {port}]"]
    if ddr:
        lines += [f"{x} -clock_fall -add_delay" for x in lines]
    return "\n".join(lines)


def warnings(d: Delays, ddr: bool) -> list[str]:
    out = []
    if d.hi < d.lo:
        out.append("max is smaller than min: the two are swapped, or a sign is wrong")
    if d.kind == "input" and not ddr and d.hi < 0:
        out.append("the chip would answer before it is asked: check the sign of the input delay")
    if d.left_inside < 1.0 and not ddr:
        out.append(f"only {d.left_inside:.2f} ns left inside the FPGA: an input or output buffer and a clock tree need more")
    if d.kind == "input" and d.valid_window <= 0:
        out.append("the data is never steady: no clock phase can capture it")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("case", choices=["system-in", "system-out", "ddr-in"])
    p.add_argument("--period", type=float, required=True)
    pair = {"type": float, "nargs": 2, "metavar": ("MIN", "MAX")}
    p.add_argument("--tco", **pair)
    p.add_argument("--data-trace", **pair, default=(0.0, 0.0))
    p.add_argument("--clk-to-chip", **pair, default=(0.0, 0.0))
    p.add_argument("--clk-to-fpga", **pair, default=(0.0, 0.0))
    p.add_argument("--tsu", type=float)
    p.add_argument("--th", type=float)
    p.add_argument("--before", type=float)
    p.add_argument("--after", type=float)
    p.add_argument("--skew", type=float)
    p.add_argument("--clock", help="name of the clock in the printed constraints")
    p.add_argument("--port")
    a = p.parse_args()
    ddr = a.case == "ddr-in"
    a.clock = a.clock or ("rx_clk" if ddr else "sys_clk")
    a.port = a.port or ("{tx_d[*]}" if a.case == "system-out" else "{rx_d[*]}")
    if a.case == "system-in":
        d = system_in(a.period, a.tco, a.data_trace, a.clk_to_chip, a.clk_to_fpga)
    elif a.case == "system-out":
        d = system_out(a.period, a.tsu, a.th, a.data_trace, a.clk_to_chip, a.clk_to_fpga)
    elif a.skew is not None:
        d = ddr_in_edge(a.period, a.skew)
    else:
        d = ddr_in_center(a.period, a.before, a.after)
    print("\n".join(d.steps))
    if d.kind == "input":
        print(f"data is steady at the pin for {d.valid_window:.3f} ns of every {d.requirement:g} ns")
    print(f"left inside the FPGA for setup: {d.requirement:g} - {d.hi:.3f} = {d.left_inside:.3f} ns")
    print(xdc(d, a.clock, a.port, ddr))
    for w in warnings(d, ddr):
        print(f"CHECK: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
