#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Synchronize a real board with the open rfsoc_mts overlay, measure the skew, and keep the record.

    python3 mts_board.py --simulate --board ZCU208                 before and after, on a simulated board
    python3 mts_board.py --board ZCU216                            the same on the board, as root
    python3 mts_board.py --board ZCU216 --log-level info           and print what AMD's driver says
    python3 mts_board.py --board ZCU216 --runs 50 --restart mts --record mts.jsonl
    python3 mts_board.py --board ZCU216 --runs 20 --restart reload --record reload.jsonl
    python3 mts_board.py --board ZCU216 --runs 1 --record power.jsonl        once after every power cycle
    python3 mts_board.py --report power.jsonl

On a board it needs PYNQ 4.1.0 or newer, for its xrfdc multi-tile calls, and the overlay from
https://github.com/strath-sdr/rfsoc_mts (pynq install git+https://github.com/strath-sdr/rfsoc_mts).
--simulate needs neither: it runs AMD's driver source on the tile model in ../driver-sim.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

LABS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LABS / "skew"), str(LABS / "mts-model"), str(LABS / "driver-sim")]
import skew  # noqa: E402

# tiles: bit mask, as the driver takes it. fs: what the overlay's converters run at, MSPS.
BOARDS = {
    "RFSoC4x2": dict(tiles=0b0101, fs=4000.0, words=8, channels="a b c d".split()),
    "ZCU208": dict(tiles=0b1111, fs=4000.0, words=8, channels=[f"{t}{b}" for t in range(4) for b in (0, 2)]),
    "ZCU216": dict(tiles=0b1111, fs=2000.0, words=4, channels=[f"{t}{b}" for t in range(4) for b in range(4)]),
}
MAX_SKEW_PS = 16000.0  # the largest skew to look for: eight 2 ns fabric clocks
REF = 2  # the tile whose PLL makes the sample clock for the others in all three overlays
TONES = {4000.0: [211.0, 229.0, 313.0, 449.0, 587.0, 733.0, 887.0, 1031.0, 1171.0, 1307.0, 1433.0],
         2000.0: [107.0, 131.0, 181.0, 251.0, 331.0, 419.0, 503.0, 587.0, 673.0, 761.0, 839.0]}


def on_grid(freqs, fs: float, n: int) -> list[float]:
    """Move each tone to the nearest frequency that repeats exactly every n samples.

    The player loops over its memory. A tone that does not close on itself jumps once per loop."""
    return [round(f * n / fs) * fs / n for f in freqs]


def waveform(freqs, fs: float, n: int, peak: int = 2**14 - 1, seed: int = 3) -> np.ndarray:
    """Several equal tones with scattered phases, scaled so that the largest sample is `peak`."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fs
    x = sum(np.cos(2 * np.pi * f * t + p) for f, p in zip(freqs, rng.uniform(0, 2 * np.pi, len(freqs))))
    return x / np.abs(x).max() * peak


# ------------------------------------------------------------------ the two kinds of board
class SimBoard:
    """AMD's driver source on simulated registers, and captures with the skew its result leaves."""

    def __init__(self, name: str, seed: int = 1, arrival_ps: float | None = None, cable_ps=None, slipped: str | None = None):
        import mts_driver as md
        self.md, self.b = md, BOARDS[name]
        self.plan = md.mm.PLANS["zcu216" if name == "ZCU216" else "open"]
        self.model = md.mm.Board() if arrival_ps is None else md.mm.Board(arrival_ps=arrival_ps)
        self.seed, self.n = seed * 1000, 4096 if name == "ZCU216" else 8192
        self.tile = {"a": 2, "b": 2, "c": 0, "d": 0}
        rng = np.random.default_rng(99)
        self.cable = rng.uniform(-15, 15, len(self.b["channels"])) if cable_ps is None else np.asarray(cable_ps, float)
        self.slipped = slipped  # a channel whose capture logic leaves reset one stream clock after the others
        self.restart("power")

    def restart(self, how: str) -> None:
        self.seed += 1
        self.now = self.md.mm.power_ups(self.plan, self.model, boots=1, mts=False, seed=self.seed)

    def sync(self, target: int, level: str) -> tuple[dict, str]:
        """ADC tiles only: in the model the DACs have no skew of their own."""
        self.seed += 1
        r = self.md.mm.power_ups(self.plan, self.model, boots=1, ref=REF, seed=self.seed, target=target)
        c = self.md.healthy(self.plan, self.seed, self.model)
        status, cfg, text = c.sync(tiles=self.b["tiles"], ref=REF, target=target, log=level)
        self.now = r
        t1 = cfg.DTC_Set_T1
        return {"ADC": dict(status=status, latency=list(cfg.Latency), offset=list(cfg.Offset), code=list(t1.DTC_Code),
                            windows=list(t1.Num_Windows), overlap=list(t1.Max_Overlap))}, text

    def capture(self, freqs) -> np.ndarray:
        rng = np.random.default_rng(self.seed)
        fs, f = self.b["fs"], np.asarray(freqs)
        out = []
        for name, mm in zip(self.b["channels"], self.cable):
            tile = self.tile.get(name, int(name[0]) if name[0].isdigit() else 0)
            tau = (self.now.skew[0, tile] - self.b["words"] * (name == self.slipped)) / fs + mm * 1e-6
            x = np.cos(2 * np.pi * f[:, None] * (np.arange(self.n) / fs - tau) + np.arange(f.size)[:, None] ** 2).sum(axis=0)
            x = x / f.size * 0.4 * (-1 if name in ("c", "d") else 1)
            out.append(np.round((x + rng.normal(0, 3e-4, self.n)) * 2**15))
        return np.array(out, dtype=np.int16)

    def temperature(self):
        return None


class PynqBoard:
    def __init__(self, name: str):
        self.name, self.b = name, BOARDS[name]
        self.restart("reload")

    def restart(self, how: str) -> None:
        """reload: download the design again, which restarts every clock, tile and FIFO. mts: nothing."""
        if how != "reload":
            return
        from pynq import PL
        from rfsoc_mts.overlay import Overlay
        PL.reset()
        self.ol = Overlay(bitfile_name="mts-bypass.xsa", dac_mts_tiles=self.b["tiles"], adc_mts_tiles=self.b["tiles"],
                          sync_on_init=False)
        n = self.ol.signal_player.length
        self.freqs = on_grid(TONES[self.b["fs"]], self.b["fs"], n)
        self.ol.signal_player.disable()
        self.ol.signal_player.load_signal(waveform(self.freqs, self.b["fs"], n))
        self.ol.signal_player.enable()

    def sync(self, target: int, level: str) -> tuple[dict, str]:
        """Init and sync, DAC tiles first, through the C library underneath PYNQ's wrapper.

        The wrapper raises an exception on any status but 0 and throws the results away, and it drops
        the driver's log when all is well. Calling the library directly keeps status, results and log."""
        import xrfdc
        from wurlitzer import pipes
        set_log_level(os.path.join(os.path.dirname(xrfdc.__file__), "libxrfdc.so"), level)
        lib, ffi, rf = xrfdc._lib, xrfdc._ffi, self.ol.rfdc
        cfgs = {k: ffi.new("XRFdc_MultiConverter_Sync_Config*") for k in ("DAC", "ADC")}
        result, text = {}, ""
        for kind, ty in (("DAC", xrfdc.DAC_TILE), ("ADC", xrfdc.ADC_TILE)):
            cfg = cfgs[kind]
            lib.XRFdc_MultiConverter_Init(cfg, ffi.NULL, ffi.NULL, REF)
            cfg.Tiles, cfg.Target_Latency = self.b["tiles"], target if kind == "ADC" else -1
            with pipes() as (out, _):
                status = lib.XRFdc_MultiConverter_Sync(rf._instance, ty, cfg)
            text += out.read()
            t1 = cfg.DTC_Set_T1
            result[kind] = dict(status=status, latency=list(cfg.Latency), offset=list(cfg.Offset), code=list(t1.DTC_Code),
                                windows=list(t1.Num_Windows), overlap=list(t1.Max_Overlap))
        # SYSREF has done its work. Stop it at the receiver so it cannot couple into the converters.
        lib.XRFdc_MTS_Sysref_Config(rf._instance, cfgs["DAC"], cfgs["ADC"], xrfdc.MTS_SYSREF_DISABLE)
        return result, text

    def capture(self, freqs) -> np.ndarray:
        return self.ol.signal_capture.capture_adc(iq=False)

    def temperature(self):
        for raw in sorted(glob.glob("/sys/bus/iio/devices/iio:device*/in_temp*_raw")):
            part = {}
            for s, default in (("raw", None), ("offset", 0), ("scale", 1)):
                p = Path(raw[: -len("raw")] + s)
                part[s] = float(p.read_text()) if p.exists() else default
            return round((part["raw"] + part["offset"]) * part["scale"] / 1000, 1)
        return None


def set_log_level(library: str, level: str) -> None:
    """PYNQ builds AMD's driver with its log level fixed at WARNING. Change it in the loaded library.

    The library's _metal structure starts with two C integers: a reference count, then the log level
    (struct metal_common_state in libmetal's sys.h)."""
    import ctypes
    (ctypes.c_int * 2).in_dll(ctypes.CDLL(library), "_metal")[1] = {"error": 3, "info": 6, "debug": 7}[level]


# ------------------------------------------------------------------ measuring and judging
def measure(board, freqs) -> dict:
    """Skew of every connected channel against the first connected one."""
    x = board.capture(freqs).astype(float)
    fs, names = board.b["fs"], board.b["channels"]
    z = np.array([skew.tones(c, freqs, fs) for c in x])  # channels x tones
    amp = np.abs(z).mean(axis=1)
    live = [i for i in range(len(names)) if amp[i] > 0.1 * amp.max()]
    peak = 20 * np.log10(np.abs(x[live]).max(axis=1) / 2**15)
    out = {"reference": names[live[0]], "peaks": [round(float(peak.min()), 1), round(float(peak.max()), 1)], "channels": {}}
    for i in live[1:]:
        s = skew.phase_slope(freqs, skew.wrap(np.degrees(np.angle(z[i] * np.conj(z[live[0]])))), MAX_SKEW_PS)
        out["channels"][names[i]] = dict(ps=round(s.skew_ps, 3), intercept=round(s.intercept_deg, 2), residual=round(s.residual_deg, 3))
    return out


def show(title: str, m: dict, fs: float) -> None:
    t1 = skew.sample_ps(fs)
    print(f"{title}: skew against channel {m['reference']}")
    for name, c in m["channels"].items():
        k = round(c["ps"] / t1)
        note = "  inverted" if abs(abs(c["intercept"]) - 180) < 20 else "" if abs(c["intercept"]) < 20 else "  not a pure delay"
        print(f"  {name:>3}  {c['ps']:+10.2f} ps = {k:+3d} samples {c['ps'] - k * t1:+7.2f} ps   at 0 Hz {c['intercept']:+7.1f} deg{note}")
    lo, hi = m["peaks"]
    print(f"  peaks {lo:.1f} to {hi:.1f} dBFS" + ("   CLIPPING" if hi > -0.5 else "   weak: expect more than 1 ps of noise" if lo < -30 else ""))


def report(rows: list[dict], fs: float, words: int) -> dict:
    """Did anything move between runs, by how much, and how sure may we be?"""
    t1 = skew.sample_ps(fs)
    runs = len(rows)
    print(f"{runs} runs, restarted by: {', '.join(sorted({r['restart'] for r in rows}))}")
    jumped = set()
    for name in rows[0]["skew"]["channels"]:
        v = np.array([r["skew"]["channels"].get(name, {}).get("ps", np.nan) for r in rows])
        steps = np.round((v - np.nanmedian(v)) / t1)
        jumped |= set(np.flatnonzero(steps != 0).tolist())
        fine = v - steps * t1
        what = "" if not steps.any() else "   jumps, samples: " + ", ".join(f"run {i + 1}: {int(steps[i]):+d}" for i in np.flatnonzero(steps)[:5])
        print(f"  {name:>3}  median {np.nanmedian(v):+9.2f} ps   spread without jumps {np.nanstd(fine):6.3f} ps rms, {np.ptp(fine[~np.isnan(fine)]):6.3f} ps peak to peak{what}")
    words_off = [i for i in jumped if all(round((rows[i]["skew"]["channels"][n]["ps"] - np.median([r["skew"]["channels"][n]["ps"] for r in rows])) / t1) % words == 0
                                         for n in rows[i]["skew"]["channels"])]
    lat = sorted({max(r["sync"]["ADC"]["latency"]) for r in rows if "sync" in r})
    bad = [i + 1 for i, r in enumerate(rows) if any(k["status"] for k in r.get("sync", {}).values())]
    print(f"  jumps on {len(jumped)} of {runs} runs" + (f", {len(words_off)} of them by whole fabric words of {words}" if jumped else ""))
    print(f"  reported ADC latency: {lat} T1" + ("" if len(lat) == 1 else "   not deterministic: set a target"))
    on = [t for t in range(4) if BOARDS[rows[0]["board"]]["tiles"] >> t & 1]
    raw = [r["sync"]["ADC"]["latency"][t] - r["sync"]["ADC"]["offset"][t] for r in rows if "sync" in r for t in on]
    if raw:  # no decimation in this overlay, so one step of delay is one T1
        print(f"  before correction: {min(raw)} to {max(raw)} T1, so a target from {max(raw)} to {min(raw) + 31} suits every start seen")
    if bad:
        print(f"  driver status not 0 on runs {bad}")
    bound = skew.jump_bound(runs, len(jumped))
    print(f"  with 95 % confidence the jump probability is below {100 * bound:.1f} %")
    return dict(jumps=len(jumped), latencies=lat, bound=bound, bad=len(bad))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", choices=BOARDS, default=os.environ.get("BOARD") if os.environ.get("BOARD") in BOARDS else "ZCU208")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--arrival", type=float, help="simulated PL SYSREF arrival, ps (1660 is marginal)")
    ap.add_argument("--slip", metavar="CHANNEL", help="simulated fault: this channel's capture logic starts one clock late")
    ap.add_argument("--target", type=int, default=-1, help="ADC target latency, T1")
    ap.add_argument("--runs", type=int, default=0, help="repeat: restart, sync, measure")
    ap.add_argument("--restart", choices=["mts", "reload", "power"], help="what to restart between runs (power: you do it by hand)")
    ap.add_argument("--record", help="append one JSON line per run to this file")
    ap.add_argument("--report", metavar="FILE", help="judge a record made earlier")
    ap.add_argument("--log-level", choices=["error", "info", "debug"], default="error")
    a = ap.parse_args(argv)
    spec = BOARDS[a.board]
    if a.report:
        rows = [json.loads(ln) for ln in Path(a.report).read_text().splitlines() if ln.strip()]
        spec = BOARDS[rows[0]["board"]]
        report(rows, spec["fs"], spec["words"])
        return 0
    board = SimBoard(a.board, arrival_ps=a.arrival, slipped=a.slip) if a.simulate else PynqBoard(a.board)
    n = board.n if a.simulate else board.ol.signal_player.length
    freqs = on_grid(TONES[spec["fs"]], spec["fs"], n)
    if a.simulate:
        print("SIMULATED BOARD: AMD's driver source, our tile model, no hardware")
    if not a.runs:
        show("before sync", measure(board, freqs), spec["fs"])
        result, text = board.sync(a.target, a.log_level)
        print(text, end="")
        for kind, r in result.items():
            print(f"{kind} sync: status {r['status']}, latency {r['latency']}, offset {r['offset']}, T1 codes {r['code']}")
        show("after sync", measure(board, freqs), spec["fs"])
        return int(any(r["status"] for r in result.values()))
    rows = []
    for i in range(a.runs):
        if i or a.restart:
            board.restart(a.restart or "mts")
        result, _ = board.sync(a.target, a.log_level)
        row = dict(board=a.board, run=i + 1, restart=a.restart or "power", time=round(time.time()), simulated=a.simulate,
                   temperature=board.temperature(), sync=result, skew=measure(board, freqs))
        rows.append(row)
        if a.record:
            with open(a.record, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    report(rows, spec["fs"], spec["words"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
