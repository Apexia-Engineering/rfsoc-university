# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The same design with the logic's delay at zero and at six clocks. The clock enable allows eight."""
import os
import re
import subprocess
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
SRC = LAB / os.environ.get("LAB_SRC", "exercise")
PERIOD = 3256                                     # ps


def ages(delay_ps: int, tmp_path) -> tuple[list[int], str]:
    """For each answer, how many clocks old the sample it describes is. -1: it describes none."""
    vvp = tmp_path / "tb.vvp"
    subprocess.run(["iverilog", "-g2012", f"-Ptb_slow.DELAY_PS={delay_ps}", "-o", vvp, LAB / "tests/tb_slow.v",
                    LAB / "rtl/sqmag_cloud.v", SRC / "slow_sqmag.v"], check=True)
    out = subprocess.run(["vvp", "-n", vvp], check=True, text=True, capture_output=True).stdout
    lines = [line for line in out.splitlines() if line.startswith("answer ")]
    old = [re.search(r"(\d+) clocks old", line) for line in lines]
    return [int(m[1]) if m else -1 for m in old], out


def test_ideal_simulation(tmp_path):
    a, out = ages(0, tmp_path)
    assert len(a) >= 20 and len(set(a)) == 1 and a[0] > 0, out


@pytest.mark.parametrize("clocks", [1.5, 6.0, 7.5])
def test_answers_do_not_depend_on_the_delay(tmp_path, clocks):
    """Anything under 8 clocks is inside the promise, so every answer must be the ideal one."""
    want, _ = ages(0, tmp_path)
    got, out = ages(int(clocks * PERIOD), tmp_path)
    assert got == want, (f"with {clocks} clocks of delay, {sum(a < 0 for a in got)} of {len(got)} answers are "
                         f"no sample's power at all:\n{out[:250]}")


def test_past_the_promise_it_must_break(tmp_path):
    """Nine clocks of delay cannot work with an enable every 8. If this passes, the test is blind."""
    want, _ = ages(0, tmp_path)
    got, _ = ages(9 * PERIOD, tmp_path)
    assert got != want
