# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 modules 6 and 7: the board script on a simulated board. No hardware is involved."""
import ctypes
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import mts_board as mb  # noqa: E402


@pytest.mark.parametrize("name", mb.BOARDS)
def test_sync_removes_whole_samples_and_leaves_the_cable(name):
    cable = np.zeros(len(mb.BOARDS[name]["channels"]))
    cable[-1] = 37.0
    b = mb.SimBoard(name, cable_ps=cable)
    freqs = mb.on_grid(mb.TONES[b.b["fs"]], b.b["fs"], b.n)
    before = mb.measure(b, freqs)["channels"]
    result, _ = b.sync(-1, "error")
    after = mb.measure(b, freqs)["channels"]
    assert result["ADC"]["status"] == 0
    assert any(abs(c["ps"]) > 200 for c in before.values())
    last = b.b["channels"][-1]
    for ch, c in after.items():
        assert c["ps"] == pytest.approx(37.0 if ch == last else 0.0, abs=0.3)


def test_a_capture_slip_moves_one_channel_and_not_its_tile():
    b = mb.SimBoard("ZCU208", slipped="12")
    b.sync(-1, "error")
    got = mb.measure(b, mb.on_grid(mb.TONES[4000.0], 4000.0, b.n))["channels"]
    assert round(got["12"]["ps"] / 250) == -8 and round(got["10"]["ps"] / 250) == 0


def test_inverted_inputs_of_the_4x2_are_named():
    b = mb.SimBoard("RFSoC4x2")
    b.sync(-1, "error")
    got = mb.measure(b, mb.on_grid(mb.TONES[4000.0], 4000.0, b.n))["channels"]
    assert abs(got["b"]["intercept"]) < 1
    assert all(abs(abs(got[c]["intercept"]) - 180) < 1 for c in "cd")


def test_tones_close_on_themselves_and_stay_in_range():
    for fs, n in ((4000.0, 8192), (2000.0, 4096)):
        f = mb.on_grid(mb.TONES[fs], fs, n)
        x = mb.waveform(f, fs, n)
        assert np.abs(x).max() == pytest.approx(2**14 - 1)
        assert max(f) < fs / 2
        cycles = np.array(f) * n / fs
        assert np.allclose(cycles, np.round(cycles))


def test_report_finds_the_jumps_of_a_marginal_board(tmp_path, capsys):
    rec = tmp_path / "runs.jsonl"
    assert mb.main(["--simulate", "--board", "ZCU216", "--runs", "150", "--restart", "power", "--arrival", "1660", "--record", str(rec)]) == 0
    rows = [json.loads(ln) for ln in rec.read_text().splitlines()]
    assert len(rows) == 150 and all(r["simulated"] for r in rows)
    got = mb.report(rows, 2000.0, 4)
    assert 1 <= got["jumps"] <= 15
    assert "whole fabric words of 4" in capsys.readouterr().out


def test_report_on_a_good_board(capsys):
    b = mb.SimBoard("ZCU208")
    f = mb.on_grid(mb.TONES[4000.0], 4000.0, b.n)
    rows = []
    for _ in range(20):
        b.restart("mts")
        sync, _ = b.sync(104, "error")
        rows.append(dict(board="ZCU208", restart="mts", sync=sync, skew=mb.measure(b, f)))
    got = mb.report(rows, 4000.0, 8)
    assert got["jumps"] == 0 and got["latencies"] == [104] and got["bound"] == pytest.approx(0.139, abs=0.001)
    raw = [lat - off for r in rows for lat, off in zip(r["sync"]["ADC"]["latency"], r["sync"]["ADC"]["offset"])]
    assert f"a target from {max(raw)} to {min(raw) + 31} suits" in capsys.readouterr().out
    assert max(raw) <= 104 <= min(raw) + 31


def test_log_level_is_the_second_integer(tmp_path):
    """Checked against a stand-in with the same first members as libmetal's struct metal_common_state."""
    src = tmp_path / "m.c"
    src.write_text("struct { int ref_count; int log_level; void *handler; } _metal = {1, 4, 0};\nint level(void) { return _metal.log_level; }\n")
    lib = tmp_path / "libm.so"
    subprocess.run(["cc", "-shared", "-fPIC", "-o", str(lib), str(src)], check=True)
    mb.set_log_level(str(lib), "info")
    assert ctypes.CDLL(str(lib)).level() == 6
