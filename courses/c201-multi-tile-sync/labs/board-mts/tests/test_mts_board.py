# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""201 modules 6 and 7: the board script on a simulated board. No hardware is involved."""
import ctypes
import json
import subprocess
import sys
import types
from contextlib import contextmanager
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


def test_inverted_inputs_of_the_4x2_are_named(capsys):
    b = mb.SimBoard("RFSoC4x2")
    b.sync(-1, "error")
    got = mb.measure(b, mb.on_grid(mb.TONES[4000.0], 4000.0, b.n))["channels"]
    assert abs(got["b"]["intercept"]) < 1
    assert all(abs(abs(got[c]["intercept"]) - 180) < 1 for c in "cd")
    mb.show("after sync", {"reference": "a", "peaks": [-12, -9], "channels": got}, 4000.0)
    lines = capsys.readouterr().out.splitlines()
    assert [ln.split()[0] for ln in lines if ln.endswith("inverted")] == ["c", "d"]


def test_sync_calls_on_a_board(monkeypatch):
    """PynqBoard.sync against a stand-in for PYNQ's library: a fresh Init before each sync, DAC tiles first."""
    calls = []

    def new(_):
        t1 = types.SimpleNamespace(DTC_Code=[0] * 4, Num_Windows=[3] * 4, Max_Overlap=[0] * 4)
        return types.SimpleNamespace(Latency=[96] * 4, Offset=[0] * 4, DTC_Set_T1=t1)

    lib = types.SimpleNamespace(
        XRFdc_MultiConverter_Init=lambda cfg, pll, t1, ref: calls.append(("init", id(cfg), pll, t1, ref)),
        XRFdc_MultiConverter_Sync=lambda rf, ty, cfg: calls.append(("sync", id(cfg), ty, cfg.Tiles, cfg.Target_Latency)) or 0,
        XRFdc_MTS_Sysref_Config=lambda rf, dac, adc, on: calls.append(("sysref", id(dac), id(adc), on)))
    fake = types.ModuleType("xrfdc")
    fake.__file__, fake.ADC_TILE, fake.DAC_TILE, fake.MTS_SYSREF_DISABLE = "/nowhere/xrfdc/__init__.py", 0, 1, 0
    fake._lib, fake._ffi = lib, types.SimpleNamespace(new=new, NULL=None)
    wurlitzer = types.ModuleType("wurlitzer")

    @contextmanager
    def pipes():
        yield types.SimpleNamespace(read=lambda: "log\n"), None

    wurlitzer.pipes = pipes
    monkeypatch.setitem(sys.modules, "xrfdc", fake)
    monkeypatch.setitem(sys.modules, "wurlitzer", wurlitzer)
    monkeypatch.setattr(mb, "set_log_level", lambda library, level: None)
    board = mb.PynqBoard.__new__(mb.PynqBoard)
    board.b, board.ol = mb.BOARDS["RFSoC4x2"], types.SimpleNamespace(rfdc=types.SimpleNamespace(_instance=None))
    result, text = board.sync(104, "info")
    (i1, dac, *_, r1), (s1, dac2, ty1, mask1, goal1), (i2, adc, *_, r2), (s2, adc2, ty2, mask2, goal2), last = calls
    assert (i1, s1, i2, s2) == ("init", "sync", "init", "sync") and dac == dac2 and adc == adc2
    assert (ty1, ty2) == (1, 0) and (goal1, goal2) == (-1, 104) and (r1, r2) == (2, 2)
    assert mask1 == mask2 == 0b0101  # the 4x2 has converters in tiles 0 and 2 only
    assert last == ("sysref", dac, adc, 0)
    assert list(result) == ["DAC", "ADC"] and result["ADC"]["latency"] == [96] * 4 and text == "log\nlog\n"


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
