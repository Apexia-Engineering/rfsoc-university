# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 5: C simulation, then the same processes with FIFOs as deep as the header says."""
from __future__ import annotations

import sys
from pathlib import Path

import hlslab
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rate  # noqa: E402

FILES = ["remove_mean.cpp", "tb_mean.cpp"]


@pytest.fixture(scope="module")
def bounded():
    return hlslab.build(__file__, FILES, {"STREAM_BOUNDED": True})


def test_c_simulation_passes_whatever_the_depth() -> None:
    done = hlslab.build(__file__, FILES)()
    assert done.returncode == 0, done.stdout + done.stderr


def test_your_depth_does_not_deadlock(bounded) -> None:
    done = bounded()
    assert done.returncode == 0, "\n" + done.stdout


def test_your_depth_keeps_the_input_running(bounded) -> None:
    depth = int(bounded().stdout.split()[2].rstrip(":"))
    assert rate.run(depth)[0] == 1.0, f"with {depth} places the input has to wait: {rate.run(depth)[0]:.3f} samples per clock"
    assert depth <= 256, "that works, but it is more memory than this needs"


def test_where_the_limit_is(bounded) -> None:
    """One thread writes early first and then late, so 63 places do. In one clock it takes 64."""
    assert [bounded(d).returncode for d in (2, 62, 63, 64)] == [4, 4, 0, 0]
    assert [rate.run(d)[0] > 0 for d in (2, 62, 63, 64)] == [False, False, False, True]


def test_the_deadlock_is_the_same_every_time(bounded) -> None:
    assert len({bounded(2).stdout for _ in range(20)}) == 1
