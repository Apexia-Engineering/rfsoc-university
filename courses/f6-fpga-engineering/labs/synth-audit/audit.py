# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Compare what you meant to build with what synthesis built.

    python audit.py build/rtl/vhdl/synth/gain_stage.json rtl/budget.yaml

The budget is yours: the width of every register, written down before you look.
A difference is not always a mistake, but it always has a reason, and you should
know it before you go on.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))     # the helpers shared by the F6 labs

import yaml  # noqa: E402

import sta  # noqa: E402

ADVICE = {
    "registers": {
        "low": "Registers are missing. A signal is narrower than you think, or its logic has no effect on any output and was removed.",
        "high": "There are more registers than you planned. A stage you forgot, or the tool copied a register with many loads.",
    },
    "latches": {"high": "Latches. Somewhere a combinational block does not assign its output in every case."},
    "dsp": {"low": "A multiplication was built from LUTs, or removed.", "high": "Something became a multiplier."},
    "bram": {"low": "A memory became registers or LUTs. Look for a reset or an asynchronous read.", "high": "An array became a memory."},
}


def audit(netlist: sta.Netlist, budget: dict) -> list[tuple[str, int, int, str]]:
    """(what, expected, built, advice) for each kind of cell."""
    u = netlist.utilization()
    want = {"registers": sum(budget["registers"].values()), **{k: budget.get(k, 0) for k in ("latches", "dsp", "bram")}}
    got = {"registers": u["Registers"], "latches": u["Latches"], "dsp": u["DSP slices"], "bram": u["Block RAM"]}
    rows = []
    for k in want:
        side = "" if got[k] == want[k] else "low" if got[k] < want[k] else "high"
        rows.append((k, want[k], got[k], ADVICE[k].get(side, "") if side else ""))
    return rows


def by_name(netlist: sta.Netlist) -> Counter:
    """Registers and latches grouped by the signal they store, as far as the names survived."""
    out: Counter = Counter()
    for n, c in netlist.cells.items():
        if c["type"] in sta.FF | sta.LATCH:
            kind = " (latch)" if c["type"] in sta.LATCH else ""
            out[netlist.labels[n].split("_reg")[0] + kind] += 1
    return out


def report(netlist: sta.Netlist, budget: dict) -> str:
    rows = audit(netlist, budget)
    out = [f"Audit of {netlist.top}", "", "  Cells        Budget   Built"]
    out += [f"  {k:10} {w:8d} {g:7d}   {'ok' if w == g else 'LOOK'}" for k, w, g, _ in rows]
    out += ["", "  What the tool kept, by name"]
    out += [f"    {n:24} {v:4d}" for n, v in sorted(by_name(netlist).items(), key=lambda kv: -kv[1])]
    out += [f"\n  {a}" for *_x, a in rows if a]
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    nl = sta.Netlist(sys.argv[1])
    budget = yaml.safe_load(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(report(nl, budget))
    return 1 if any(w != g for _, w, g, _ in audit(nl, budget)) else 0


if __name__ == "__main__":
    sys.exit(main())
