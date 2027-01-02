# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 7: your test bench must pass the good RTL and fail each broken one."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB.parent / "scheduler")]
import cosim  # noqa: E402
import sched  # noqa: E402


def test_the_good_rtl_passes() -> None:
    r = cosim.cosim(0)
    assert (r["csim"], r["post"]) == (0, 0), cosim.show(r) + "\n" + r["text"]


@pytest.mark.parametrize("bug", [1, 2, 3])
def test_a_broken_rtl_fails(bug: int) -> None:
    r = cosim.cosim(bug)
    assert r["csim"] == 0, "the C++ is right, so C simulation has to pass"
    assert r["post"] != 0, f"your test bench returns 0 although {cosim.BUGS[bug]}"


def test_latency_is_what_the_schedule_says() -> None:
    """One clock to see ap_start, then (1024 - 1) x 1 + 4. Not pipelined, so the interval is one more."""
    r = cosim.cosim(0)
    want = 1 + sched.schedule(sched.energy()).latency
    assert r["latency"] == [want] and r["interval"] == [want + 1]
