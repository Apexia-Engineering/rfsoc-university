# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The parts around the thinning: the frame watch, the budget, and the loop that feeds the plot."""
import asyncio
import contextlib
import os
import sys
import types
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C110_SRC", "starter")), str(LAB)]
import budget  # noqa: E402
import dashboard as db  # noqa: E402
import frames  # noqa: E402


def test_budget_numbers():
    assert budget.coverage(30) == pytest.approx(0.0004)
    assert budget.coverage(30, 1024) == pytest.approx(0.4096)
    assert budget.catch_per_second(30, 1e-3) == pytest.approx(0.0304)
    r = [x for _, x in budget.rates(30, 1024)]
    assert r[:4] == pytest.approx([9.8304e9, 1.2288e9, 4.96e9, 1.25e8]) and r[4] == 983040


def test_two_live_averages_move_as_predicted():
    rng = np.random.default_rng(3)
    for m in (16, 256, 1024):
        a, b = frames.noise_average(rng, m), frames.noise_average(rng, m)
        d = 10 * np.log10(a / b)
        assert np.sqrt(np.mean(d**2)) == pytest.approx(frames.expected_change_db(m), rel=0.06)
        assert frames.verdict(a, b, m).startswith("live")


def test_stuck_and_half_old():
    a, b = (frames.noise_average(np.random.default_rng(s), 1024) for s in (1, 2))
    assert frames.verdict(a, a, 1024).startswith("STUCK")
    assert frames.verdict(a, np.concatenate([b[:3000], a[3000:]]), 1024).startswith("PARTLY OLD")
    assert frames.verdict(a, np.round(0.99 * a + 0.01 * b), 1024).startswith("SUSPECT")


class FakeFigure:
    def __init__(self):
        self.data = [types.SimpleNamespace(x=None, y=None)]
        self.messages = 0

    @contextlib.contextmanager
    def batch_update(self):
        yield
        self.messages += 1


def test_the_plot_gets_the_tone_and_few_points():
    d = db.Dashboard(db.SimulatedSource(), columns=500)
    d.figure, d.note = FakeFigure(), types.SimpleNamespace(value="")
    info = d.step()
    assert info["peak_mhz"] == pytest.approx(1300, abs=0.075) and info["peak_db"] == pytest.approx(-12.04, abs=1.5)
    t = d.figure.data[0]
    assert len(t.y) <= 500 and t.y.dtype == np.float32 and d.figure.messages == 1
    assert t.y.max() == pytest.approx(info["peak_db"], abs=1e-4), "the tone fell between the points"
    assert d.note.value.startswith("live")


def test_a_repeated_buffer_is_reported():
    src = db.SimulatedSource()
    once = src.frame(16)
    src.frame = lambda averages: once
    d = db.Dashboard(src)
    assert d.step()["fresh"]
    info = d.step()
    assert not info["fresh"] and "REPEATED FRAME" in d.status(info) and d.watch.run == 1
    assert "2 frames, 1 repeated, stuck for the last 1" in d.status(info)


def test_a_retune_moves_the_axis_and_not_the_tone():
    src = db.SimulatedSource()
    d = db.Dashboard(src)
    for centre in (1228.8, 1310.0):
        src.tune(centre)
        mhz, _, _ = src.frame(1)
        assert mhz[2048] == pytest.approx(centre) and d.step()["peak_mhz"] == pytest.approx(1300, abs=0.075)


def test_sliders_get_a_turn_while_frames_run():
    """Other work on the event loop must run between frames, and stop must stop."""
    d = db.Dashboard(db.SimulatedSource(n=256), max_fps=500)

    async def session():
        task = asyncio.get_running_loop().create_task(d.run())
        while d.watch.seen < 3:
            await asyncio.sleep(0)
        d.averages = 4                          # what a slider's callback does
        d.source.tune(1310.0)
        seen = d.watch.seen
        while d.watch.seen < seen + 3:
            await asyncio.sleep(0)
        d.running = False
        await task
    asyncio.run(asyncio.wait_for(session(), 20))
    assert d.watch.repeats == 0 and not d.running
    assert d.step()["peak_mhz"] == pytest.approx(1300, abs=1.3)


def test_real_widgets_if_they_are_installed():
    go = pytest.importorskip("plotly.graph_objects")
    pytest.importorskip("anywidget")
    d = db.Dashboard(db.SimulatedSource())
    d.figure = go.FigureWidget(go.Scattergl())
    d.step()
    assert len(d.figure.data[0].y) == 1024
