# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check a constraints file against the top level it belongs to, before a long build does.

    python xdc_lint.py rtl/heartbeat_top.vhd constraints/heartbeat_top.xdc
    python xdc_lint.py top.sv top.xdc --expect clk200_p=200

It knows the questions Vivado asks late: does every port have a pin and a
voltage standard, does every clock have a period, does every input and output
have a requirement, and does every constraint name something that exists.
--expect gives a clock's frequency in MHz, from the board's manual.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))     # the helpers shared by the F6 labs

import xdc  # noqa: E402

BUFG_MAX_MHZ = 775.0      # DS926: the fastest global clock buffer, -2 grade at 0.85 V


def ports(path: Path) -> dict[str, str]:
    """{port bit: 'in' or 'out'} of the one entity or module in a file."""
    text = path.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    if path.suffix == ".vhd":
        text = re.sub(r"--.*", "", text)
        body = re.search(r"entity\s+\w+\s+is\s+(?:generic\s*\(.*?\)\s*;\s*)?port\s*\((.*?)\)\s*;\s*end", text, re.S | re.I)
        found = re.findall(r"([\w\s,]+):\s*(in|out|inout)\s+(\w+)\s*(?:\((\d+)\s+downto\s+(\d+)\))?", body[1], re.I)
        items = [(n.strip(), d.lower(), hi, lo) for names, d, _t, hi, lo in found for n in names.split(",")]
    else:
        text = re.sub(r"//.*", "", text)
        body = re.search(r"module\s+\w+\s*(?:#\s*\(.*?\)\s*)?\((.*?)\)\s*;", text, re.S)
        found = re.findall(r"(input|output|inout)\s+(?:logic|wire|reg)?\s*(?:\[\s*(\d+)\s*:\s*(\d+)\s*\])?\s*(\w+)", body[1])
        items = [(n, d.replace("put", ""), hi, lo) for d, hi, lo, n in found]
    for name, direction, hi, lo in items:
        if hi:
            out.update({f"{name}[{i}]": direction for i in range(int(lo), int(hi) + 1)})
        else:
            out[name] = direction
    return out


def lint(port_dir: dict[str, str], commands: list, expect: dict[str, float] | None = None) -> list[str]:
    """Every problem found, as one line of text each."""
    found: list[str] = []
    prop: dict[str, dict[str, str]] = {"PACKAGE_PIN": {}, "IOSTANDARD": {}}
    clocks: dict[str, int] = {}
    clock_ports: dict[str, tuple[float, int]] = {}
    timed: set[str] = set()

    def match(q, line: int, what: str) -> list[str]:
        if not isinstance(q, xdc.Query) or q.kind not in ("get_ports", "all_inputs", "all_outputs"):
            return []
        if q.kind != "get_ports":
            side = "in" if q.kind == "all_inputs" else "out"
            return [p for p, d in port_dir.items() if d == side]
        hits = [p for p in port_dir if q.match(p) or q.match(p.split("[")[0])]
        for pat in q.patterns:
            one = xdc.Query("get_ports", [pat])
            if not any(one.match(p) or one.match(p.split("[")[0]) for p in port_dir):
                near = [p for p in port_dir if p.lower() == pat.lower()]
                hint = f" Did you mean '{near[0]}'? Names are case sensitive." if near else ""
                found.append(f"line {line}: no port matches '{pat}', so this {what} is dropped.{hint}")
        return hits

    for c in commands:
        if c.name == "create_clock":
            period, name = c.opts.get("-period"), str(c.opts.get("-name", ""))
            for q in c.targets():
                for p in match(q, c.line, "clock"):
                    clock_ports[p] = (period, c.line)
                    name = name or p
            clocks[name] = c.line
        elif c.name == "set_property":
            pairs = {}
            if "-dict" in c.opts:
                words = str(c.opts["-dict"]).split()
                pairs = dict(zip(words[::2], words[1::2]))
            elif len(c.args) >= 2 and not isinstance(c.args[1], xdc.Query):
                pairs = {str(c.args[0]): str(c.args[1])}
            for q in c.targets():
                for p in match(q, c.line, "property"):
                    for key, value in pairs.items():
                        if key in prop:
                            prop[key][p] = value
        elif c.name in ("set_input_delay", "set_output_delay"):
            clk = c.opts.get("-clock")
            clk = clk.patterns[0] if isinstance(clk, xdc.Query) else clk
            if clk not in clocks:
                later = [k.line for k in commands if k.name == "create_clock" and k.opts.get("-name") == clk]
                why = f"it is created later, on line {later[0]}" if later else "nothing creates it"
                found.append(f"line {c.line}: clock '{clk}' is used here but {why}, so this constraint is dropped")
                for q in c.targets():
                    match(q, c.line, "constraint")
                continue
            for q in c.targets():
                timed.update(match(q, c.line, "delay"))
        elif c.name in ("set_false_path", "set_max_delay"):
            for side in ("-from", "-to"):
                timed.update(match(c.opts.get(side), c.line, "exception"))

    for p, d in port_dir.items():
        if p not in prop["PACKAGE_PIN"]:
            found.append(f"port {p} has no PACKAGE_PIN (Vivado's check UCIO-1 stops the bitstream)")
        if p not in prop["IOSTANDARD"]:
            found.append(f"port {p} has no IOSTANDARD (Vivado's check NSTD-1 stops the bitstream)")
        partner = re.sub(r"_n$", "_p", p)
        is_clock = re.search(r"clk|clock", p, re.I) is not None
        if is_clock and p not in clock_ports and not (partner != p and partner in clock_ports):
            found.append(f"port {p} looks like a clock but has no create_clock, so nothing it drives is checked")
        if partner != p and p in clock_ports and partner in clock_ports:
            found.append(f"line {clock_ports[p][1]}: {p} and {partner} both have a clock. Put it on the positive half only")
        if not is_clock and p not in timed:
            found.append(f"port {p} has no {'input' if d == 'in' else 'output'} delay and no exception, so its timing is unknown")

    used: dict[str, str] = {}
    for p, pin in prop["PACKAGE_PIN"].items():
        if pin in used:
            found.append(f"pin {pin} is given to both {used[pin]} and {p}")
        used.setdefault(pin, p)

    for p, (period, line) in clock_ports.items():
        mhz = 1000.0 / period
        if expect and p in expect and abs(mhz / expect[p] - 1) > 1e-3:
            extra = " The period is in nanoseconds: you may have typed the frequency." if abs(period / expect[p] - 1) < 1e-3 else ""
            found.append(f"line {line}: {p} is constrained to {mhz:.4g} MHz but the board gives {expect[p]:g} MHz.{extra}")
        elif mhz > BUFG_MAX_MHZ:
            found.append(f"line {line}: {mhz:.0f} MHz is faster than any global clock buffer in the chip ({BUFG_MAX_MHZ:g} MHz)")
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("top", type=Path)
    ap.add_argument("constraints", type=Path)
    ap.add_argument("--expect", nargs="*", default=[], metavar="PORT=MHZ")
    a = ap.parse_args()
    expect = {k: float(v) for k, v in (e.split("=") for e in a.expect)}
    p = ports(a.top)
    print(f"{a.top.name}: {len(p)} port bits")
    try:
        found = lint(p, xdc.read(a.constraints), expect)
    except xdc.XdcError as e:
        print(f"{a.constraints.name}: {e}")
        return 1
    for f in found:
        print(f"  {f}")
    print(f"{a.constraints.name}: {len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
