# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 4: right answers first, then fast enough."""
from pathlib import Path

import f6lab
import sta

LAB = Path(__file__).resolve().parent.parent


def test_right_answers():
    f6lab.run(LAB, ["sum8"], "sum8", "cocotb_sum8")


def test_meets_491_52_mhz():
    js = f6lab.synth([f6lab.source(LAB, "sum8")], "sum8", f6lab.build_root(LAB, "synth"))
    t = sta.load(js, LAB / "constraints" / "sum8.xdc")
    print(t.summary() + "\n\n" + t.path_report(t.paths[0]))
    assert not t.no_clock
    assert t.wns >= 0, f"WNS {t.wns:.3f} ns: {t.failing} endpoints are late. Split the longest path with a register"
