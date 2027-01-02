# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A live spectrum in a notebook: one Plotly trace, a few widgets, and proof that it is live.

    from dashboard import Dashboard, SimulatedSource
    d = Dashboard(SimulatedSource())
    d.show()

A source is any object with
    frame(averages) -> (mhz, dbfs, raw words)        one fresh spectrum
    tune(mhz)                                        move the centre frequency
so the same dashboard shows a simulation, the base overlay, or the spectrum analyzer of module 12.
Plotly and ipywidgets are imported only by show(), so the rest can be tested without them.
"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / os.environ.get("C110_SRC", "solution")))
import thin  # noqa: E402
from frames import FrameWatch  # noqa: E402


def spectrum_db(iq: np.ndarray, window: np.ndarray) -> np.ndarray:
    """Averaged spectrum in dBFS, lowest frequency first. iq: (averages, n). A complex tone of
    amplitude 1.0 on a bin reads 0 dBFS."""
    p = np.abs(np.fft.fft(iq * window, axis=1) / window.sum()) ** 2
    return 10 * np.log10(np.fft.fftshift(p.mean(axis=0)) + 1e-30)


class SimulatedSource:
    """A tone in noise. It models no converter; it is here so the dashboard runs anywhere."""

    def __init__(self, tone_mhz=1300.0, amp=0.25, fs_mhz=307.2, centre=1228.8, n=4096, noise_dbfs=-69.0, seed=1):
        self.tone, self.amp, self.fs, self.centre, self.n = tone_mhz, amp, fs_mhz, centre, n
        self.sigma = np.sqrt(10 ** (noise_dbfs / 10) / 2)
        self.rng, self.window = np.random.default_rng(seed), np.hanning(n + 1)[:-1]

    def tune(self, mhz: float) -> None:
        self.centre = float(mhz)

    def frame(self, averages: int = 1):
        t = np.arange(averages * self.n) / self.fs
        x = self.amp * np.exp(2j * np.pi * ((self.tone - self.centre) * t + self.rng.random()))
        if abs(self.tone - self.centre) > self.fs / 2:
            x[:] = 0                                # the decimation filter took it out
        x = x + self.sigma * (self.rng.standard_normal(len(t)) + 1j * self.rng.standard_normal(len(t)))
        words = np.round(np.stack([x.real, x.imag], 1) * 32768).astype(np.int16)
        iq = (words[:, 0] + 1j * words[:, 1]).reshape(averages, self.n) / 32768
        mhz = self.centre + (np.arange(self.n) - self.n // 2) * self.fs / self.n
        return mhz, spectrum_db(iq, self.window), words


class BaseOverlaySource:
    """Receiver channel 3 (ADC_A) of the base overlay: 2457.6 MSPS complex, one burst per average."""

    def __init__(self, base, channel: int = 3, n: int = 4096):
        import xrfdc
        self.ch, self.n, self._event = base.radio.receiver.channel[channel], n, xrfdc.EVENT_MIXER
        self.fs, self.window = 2457.6, np.hanning(n + 1)[:-1]

    @property
    def centre(self) -> float:
        return -self.ch.adc_block.MixerSettings["Freq"]

    def tune(self, mhz: float) -> None:
        self.ch.adc_block.MixerSettings["Freq"] = -float(mhz)
        self.ch.adc_block.UpdateEvent(self._event)          # without this the old frequency keeps running

    def frame(self, averages: int = 1):
        iq = np.stack([np.array(self.ch.transfer(self.n)) for _ in range(averages)])
        mhz = self.centre + (np.arange(self.n) - self.n // 2) * self.fs / self.n
        return mhz, spectrum_db(iq, self.window), iq


class Dashboard:
    def __init__(self, source, columns: int = 1024, max_fps: float = 15, clock=time.monotonic):
        self.source, self.columns, self.max_fps, self._clock = source, columns, max_fps, clock
        self.averages, self.running, self.watch = 16, False, FrameWatch()
        self.figure = self.note = self._task = None
        self.step_s = 0.0

    # ------------------------------------------------------------ one frame, no widgets needed
    def step(self) -> dict:
        """Get one frame, thin it, draw it. Returns what it did, for the status line and the tests."""
        begin = self._clock()
        mhz, db, words = self.source.frame(self.averages)
        fresh = self.watch.check(words)
        x, y = thin.thin_peak(mhz, db, self.columns)
        if self.figure is not None:
            with self.figure.batch_update():            # one message to the browser, not two
                self.figure.data[0].x, self.figure.data[0].y = x.astype(np.float32), y.astype(np.float32)
        self.step_s = self._clock() - begin
        k = int(np.argmax(db))
        info = {"fresh": fresh, "points": len(y), "peak_mhz": float(mhz[k]), "peak_db": float(db[k])}
        if self.note is not None:
            self.note.value = self.status(info)
        return info

    def status(self, info: dict) -> str:
        live = "live" if info["fresh"] else "REPEATED FRAME: what you see is old"
        return (f"{live} | {self.watch} | peak {info['peak_mhz']:.3f} MHz, {info['peak_db']:.1f} dBFS | "
                f"{1000 * self.step_s:.0f} ms of work a frame")

    async def run(self) -> None:
        """Frames until `running` is False. The await is what lets the sliders work: the notebook's
        event loop handles their messages only while this coroutine is waiting."""
        self.running = True
        try:
            while self.running:
                begin = self._clock()
                self.step()
                await asyncio.sleep(max(0.005, 1 / self.max_fps - (self._clock() - begin)))
        finally:
            self.running = False

    # -------------------------------------------------------------------- the notebook part
    def show(self):
        import ipywidgets as w
        import plotly.graph_objects as go
        from IPython.display import display

        self.figure = go.FigureWidget(go.Scattergl(mode="lines", line={"width": 1}))
        self.figure.update_layout(xaxis_title="RF frequency (MHz)", yaxis_title="Level (dBFS)",
                                  yaxis_range=[-130, 5], height=420, uirevision="keep")     # keeps your zoom
        self.note = w.Label()
        averages = w.SelectionSlider(options=[1, 4, 16, 64, 256], value=self.averages, description="averages")
        centre = w.BoundedFloatText(value=self.source.centre, min=10, max=2400, step=1, description="centre MHz")
        go_stop = w.ToggleButton(value=False, description="run")
        averages.observe(lambda c: setattr(self, "averages", c["new"]), names="value")
        centre.observe(lambda c: self.source.tune(c["new"]), names="value")

        def toggle(change):
            if change["new"]:
                if self._task is None or self._task.done():
                    self._task = asyncio.get_running_loop().create_task(self.run())
            else:
                self.running = False
        go_stop.observe(toggle, names="value")
        self.step()
        display(w.VBox([w.HBox([go_stop, averages, centre]), self.figure, self.note]))
