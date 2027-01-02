# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks for plan.py. C150_SRC picks the folder: starter (yours) or solution."""
import numpy as np
import plan
import pytest

from hardware_models import late_sum

# core_info.tab of the design in module 2, from CASPER's own Python (mlib_devel, branch m2022a, exec_flow.py --middleware).
MODULE_2 = {"snap_ss_bram": 0xA0000000, "spec": 0xA0004000, "trace": 0xA0005000, "count_hi": 0xA0006000, "count_lo": 0xA0006004,
            "ctrl": 0xA0006008, "gain": 0xA000600C, "snap_ss_ctrl": 0xA0006010, "snap_ss_status": 0xA0006014, "trace_wr": 0xA0006018,
            "sys": 0xA0006020}


def test_the_map_casper_made():
    got = plan.address_map({"snap_ss_bram": 1024 * 16, "spec": 512 * 8, "trace": 1024 * 4},
                           ["ctrl", "gain", "count_lo", "count_hi", "trace_wr", "snap_ss_ctrl", "snap_ss_status"])
    assert got == MODULE_2


def test_the_published_spectrometer():
    """From the header of rfsoc4x2_tut_spec_cx.fpg. Its 13 registers fill a block of 64 bytes."""
    mem = {"snap": 0x40000, "snap1": 0x40000, "rfdc": 0x40000, **{f"q{i}": 0x800 for i in range(1, 9)}}
    got = plan.address_map(mem, [f"r{i:02d}" for i in range(13)])
    assert got["q1"] == 0xA00C0000 and got["r00"] == 0xA00C4000 and got["sys"] == 0xA00C4040


def test_one_register_comes_after_sys():
    assert plan.address_map({}, ["led"]) == {"sys": 0xA0000000, "led": 0xA0000020}
    assert plan.address_map({"odd": 3000}, [])["sys"] == 0xA0001000


@pytest.mark.parametrize("slack", [-0.001, -0.1, -0.8])
def test_corner_pairs_find_a_late_carry(slack):
    pairs = plan.corner_pairs()
    assert 1 <= len(pairs) <= 10 and all(0 <= v < 1 << 32 for p in pairs for v in p)
    assert all(int(late_sum(a, b, +0.1)[0]) == (a + b) % 2**32 for a, b in pairs)
    assert any(int(late_sum(a, b, slack)[0]) != (a + b) % 2**32 for a, b in pairs)


def test_read_running():
    values = iter([100, 1100, 2000 ^ (1 << 20), 3000, 4000, 5000])
    assert plan.read_running(lambda: next(values), 2000) == 1100
    assert plan.read_running(lambda: next(values), 2000) == 5000      # the torn one came first: that pair is thrown away
    wrap = iter([2**32 - 10, 20])
    assert plan.read_running(lambda: next(wrap), 2000) == 20
    rng = np.random.default_rng(0)
    with pytest.raises(RuntimeError):
        plan.read_running(lambda: int(rng.integers(2**32)), 10)
