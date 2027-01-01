# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 module 3: AMD's driver on simulated registers, against our reading of it and AMD's own numbers."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import mts_driver as md  # noqa: E402

mm = md.mm


def test_healthy_group_aligns():
    c, status, cfg, text = md.run(None, mm.PLANS["open"], -1, "info")
    assert status == 0
    assert len(set(cfg.Latency)) == 1
    assert "DTC Scan PLL" in text and text.count("ADC2: 0") == 2  # only the clock source tile has a PLL scan
    for t in range(4):
        assert list(c.s.delay[md.ADC][t]) == [cfg.Offset[t]] * 4  # every FIFO of the tile gets the same delay


@pytest.mark.parametrize("plan", mm.PLANS)
def test_python_port_matches_amd(plan):
    """60 power-ups: codes, latencies, offsets and status from mts_model.py equal the C driver's."""
    plan = mm.PLANS[plan]
    rng = np.random.default_rng(9)
    for boot in range(60):
        board = mm.Board(sysref_skew=tuple(rng.uniform(0, 120, 4)), sysref_jitter=float(rng.uniform(0.2, 2)))
        target = int(rng.choice([-1, 6 * plan.w, 13 * plan.w, 16 * plan.w]))
        r = mm.power_ups(plan, board, boots=1, seed=boot, target=target, ref=2)
        c = md.Converter(plan)
        for t in range(4):
            c.set_flags(md.ADC, t, r.flags[t])
            c.set_marker(md.ADC, t, r.count[0, t], r.loc[0, t])
        status, cfg, _ = c.sync(ref=2, target=target)
        assert status == r.status[0]
        assert list(cfg.DTC_Set_T1.DTC_Code) == [r.codes[t] for t in range(4)]
        assert list(cfg.Latency) == list(r.latency[0]) and list(cfg.Offset) == list(r.offset[0])


def test_xapp1349_example_log():
    """AMD's app note prints markers 9,8 and 10,4 with 12 words per clock and a 384 T1 SYSREF."""
    plan = mm.Plan("xapp1349", 2949.12, 1, 12, 7.68)
    c = md.Converter(plan)
    for t, (n, lane) in enumerate([(9, 8), (10, 4), (10, 4), (10, 4)]):
        c.set_marker(md.ADC, t, n, lane)
    status, cfg, text = c.sync(ref=2)
    assert status == 0
    assert "SysRef period in terms of ADC T1s = 384" in text and "ADC target latency = 116" in text
    assert list(cfg.Offset) == [8, 0, 0, 0]
    assert list(cfg.Latency) == [124] * 4  # the app note prints 116 here


def test_latencies_either_side_of_a_sysref_edge():
    """99 words and 1 word are 2 words apart, not 98: the driver folds by one SYSREF period."""
    c = md.Converter(mm.PLANS["open"])
    for t, n in enumerate([1, 99, 1, 0]):
        c.set_marker(md.ADC, t, n, 0)
    status, cfg, text = c.sync(ref=0)
    assert status == 0 and "ADC1 latency offset by a SysRef period to -8" in text
    assert list(cfg.Offset) == [0, 16, 0, 8]


@pytest.mark.parametrize("fault,status", [
    ("no-pl-sysref", 2 | 4096), ("no-analog-sysref", 4), ("noisy-sysref", 128), ("tile-stopped", 64),
    ("not-built-for-mts", 512), ("pl-sysref-flickers", 8), ("tiles-far-apart", 16), ("target-too-low", 32),
    ("target-too-high", 16)])
def test_every_fault_has_its_own_code(fault, status):
    _, got, _, text = md.run(fault, mm.PLANS["open"], -1, "error")
    assert got == status, f"{fault}: {md.explain(got)}"
    assert text.startswith("metal: error:")


def test_two_messages_that_hide_the_number_you_need():
    """The driver clips, or raises the target, before it prints. Ask for debug level to see the truth."""
    _, _, _, text = md.run("tiles-far-apart", mm.PLANS["open"], -1, "debug")
    assert "correction delay 31 required exceeds maximum (31)" in text
    assert "delta 40" in text
    _, _, cfg, text = md.run("target-too-low", mm.PLANS["open"], -1, "error")
    assert "target latency of 96 < minimum possible 96" in text
    assert len(set(cfg.Latency)) == 1  # aligned anyway, just not at the target


def test_dac_group():
    plan = mm.PLANS["open"]
    c = md.healthy(plan, ty=md.DAC)
    status, cfg, text = c.sync(md.DAC, ref=2)
    assert status == 0 and "DAC target latency" in text and len(set(cfg.Latency)) == 1


def test_reusing_a_config_can_pick_the_wrong_window():
    """Init sets the codes to -1. Skip it, and each tile is fitted to the codes the others had last time.

    Here the old codes came from another sample rate. They drag tile 0 one whole window down, which is
    one sample clock of skew with a return code of 0."""
    c = md.healthy(mm.PLANS["open"])
    _, cfg, _ = c.sync(ref=2)
    first = list(cfg.DTC_Set_T1.DTC_Code)
    for t, old in enumerate([18, 15, 60, 12]):
        cfg.DTC_Set_T1.DTC_Code[t] = old
    status, cfg, _ = c.sync(ref=2, cfg=cfg)
    assert status == 0
    moved = first[0] - cfg.DTC_Set_T1.DTC_Code[0]
    assert 35 < moved < 48  # about 250 ps / 6 ps per code


def test_a_later_sysref_moves_every_code_to_the_next_window_together():
    """150 ps later is 25 codes less, to 32. The window above, at 74, is nearer to 64, so all tiles take it."""
    plan, old = mm.PLANS["open"], mm.Board()
    later = mm.Board(sysref_skew=tuple(s + 150 for s in old.sysref_skew))
    codes = [list(md.healthy(plan, 1002, b).sync(ref=2, log="error")[1].DTC_Set_T1.DTC_Code) for b in (old, later)]
    assert codes == [[62, 59, 57, 54], [79, 76, 74, 71]]
