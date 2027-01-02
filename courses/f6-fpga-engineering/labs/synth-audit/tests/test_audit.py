# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 7: the design works, and synthesis built what your budget says."""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import yaml  # noqa: E402

import audit  # noqa: E402
import f6lab  # noqa: E402
import sta  # noqa: E402


def budget() -> dict:
    return yaml.safe_load((LAB / os.environ.get("F6_SRC", "rtl") / "budget.yaml").read_text())


def test_budget_comes_from_the_ports_and_the_comments():
    total = sum(budget()["registers"].values())
    assert total == 60, f"your budget adds up to {total} registers. Go through the code once more, register by register"


def test_it_works():
    f6lab.run(LAB, ["gain_stage"], "gain_stage", "cocotb_gain_stage")


def test_built_what_you_meant():
    js = f6lab.synth([f6lab.source(LAB, "gain_stage")], "gain_stage", f6lab.build_root(LAB, "synth"))
    nl = sta.Netlist(js)
    assert all(w == g for _, w, g, _ in audit.audit(nl, budget())), "\n" + audit.report(nl, budget())
