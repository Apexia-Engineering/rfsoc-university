#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run AMD's own multi-tile sync code on your laptop and read the log it prints.

    python3 mts_driver.py                            a healthy four-tile ADC group
    python3 mts_driver.py --fault no-pl-sysref       one of the faults below
    python3 mts_driver.py --target 104               pin the latency
    python3 mts_driver.py --log debug                everything the driver can say
    python3 mts_driver.py --faults                   every fault, one line each

amd/xrfdc_mts.c is AMD's driver source, unmodified (MIT license). It is compiled against
shim/xrfdc.h and sim/converter.c, which answer its register reads from the tile model in
../mts-model. So the decisions, the arithmetic, the messages and the return codes are AMD's. The
SYSREF flags and marker counts it is fed are ours, and no board was involved.
"""
from __future__ import annotations

import argparse
import ctypes as ct
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mts-model"))
import mts_model as mm  # noqa: E402

ADC, DAC = 0, 1
STATUS = {1: "NOT_SUPPORTED", 2: "TIMEOUT", 4: "MARKER_RUN", 8: "MARKER_MISM", 16: "DELAY_OVER", 32: "TARGET_LOW",
          64: "IP_NOT_READY", 128: "DTC_INVALID", 512: "NOT_ENABLED", 2048: "SYSREF_GATE_ERROR",
          4096: "SYSREF_FREQ_NDONE", 8192: "BAD_REF_TILE"}
LEVELS = {"error": 3, "info": 6, "debug": 7}


def explain(status: int) -> str:
    """Split a return code into its bits: 24 is DELAY_OVER + MARKER_MISM."""
    return " + ".join(name for bit, name in STATUS.items() if status & bit) or "OK"


I4 = ct.c_int * 4


class Dtc(ct.Structure):
    _fields_ = [("RefTile", ct.c_uint32), ("IsPLL", ct.c_uint32), ("Target", I4), ("Scan_Mode", ct.c_int), ("DTC_Code", I4),
                ("Num_Windows", I4), ("Max_Gap", I4), ("Min_Gap", I4), ("Max_Overlap", I4)]


class Config(ct.Structure):
    _fields_ = [("RefTile", ct.c_uint32), ("Tiles", ct.c_uint32), ("Target_Latency", ct.c_int), ("Offset", I4), ("Latency", I4),
                ("Marker_Delay", ct.c_int), ("SysRef_Enable", ct.c_int), ("DTC_Set_PLL", Dtc), ("DTC_Set_T1", Dtc)]


U = ct.c_uint32


class Sim(ct.Structure):
    """Keep in step with Sim in sim/converter.c."""

    _fields_ = [(n, U) for n in ("pl_sysref_alive", "sysref_words", "freq_done", "decim", "interp", "rd_words", "wr_words",
                                 "mixer_mode", "datapath_mode")] + [
        ("tile_state", U * 4 * 2), ("mts_enabled", U * 4 * 2), ("block0", U * 4 * 2), ("scan_pll", U * 4 * 2),
        ("count", U * 4 * 4 * 2), ("loc", U * 4 * 4 * 2), ("done", U * 4 * 2), ("flags", ct.c_uint8 * 128 * 4 * 2 * 2),
        ("delay", U * 4 * 4 * 2), ("sysref_capture", U * 4 * 2)]


def build() -> ct.CDLL:
    src = [HERE / "amd/xrfdc_mts.c", HERE / "sim/converter.c"]
    lib = HERE / "build" / "libmts.so"
    need = [*src, HERE / "shim/xrfdc.h"]
    if not lib.exists() or lib.stat().st_mtime < max(p.stat().st_mtime for p in need):
        lib.parent.mkdir(exist_ok=True)
        subprocess.run([os.environ.get("CC", "cc"), "-shared", "-fPIC", "-O1", "-Wall", f"-I{HERE / 'shim'}", "-o", str(lib),
                        *map(str, src)], check=True)
    dll = ct.CDLL(str(lib))
    dll.sim_state.restype = ct.POINTER(Sim)
    dll.sim_text.restype = ct.c_char_p
    if dll.sim_size() != ct.sizeof(Sim):
        raise RuntimeError("class Sim does not match sim/converter.c")
    return dll


class Converter:
    """A simulated RF Data Converter with AMD's driver on top."""

    def __init__(self, plan: mm.Plan):
        self.plan, self.dll = plan, build()
        s = self.s = self.dll.sim_state().contents
        ct.memset(ct.addressof(s), 0, ct.sizeof(s))
        s.pl_sysref_alive, s.freq_done = 1, 1
        s.sysref_words = round(plan.period / plan.w)
        s.decim = s.interp = plan.decim
        s.rd_words = s.wr_words = plan.words
        s.mixer_mode = 4  # real to real
        for ty in (ADC, DAC):
            for t in range(4):
                s.tile_state[ty][t], s.mts_enabled[ty][t], s.block0[ty][t], s.done[ty][t] = 15, 1, 1, 1

    def set_flags(self, ty: int, tile: int, flags, pll: bool = False) -> None:
        for i, f in enumerate(flags):
            self.s.flags[ty][int(pll)][tile][i] = int(f)

    def set_marker(self, ty: int, tile: int, count: int, loc: int, fifo: int | None = None) -> None:
        for f in range(4) if fifo is None else [fifo]:
            self.s.count[ty][tile][f], self.s.loc[ty][tile][f] = int(count), int(loc)

    def sync(self, ty: int = ADC, tiles: int = 0xF, ref: int = 0, target: int = -1, log: str = "info", cfg: Config | None = None):
        """XRFdc_MultiConverter_Init, then XRFdc_MultiConverter_Sync. Returns status, config, log text."""
        self.dll.sim_reset(LEVELS[log])
        if cfg is None:
            cfg = Config()
            self.dll.sim_init(ct.byref(cfg), None, None, ref)
        cfg.Tiles, cfg.Target_Latency = tiles, target
        status = self.dll.sim_sync(ty, ct.byref(cfg))
        return status, cfg, self.dll.sim_text().decode()


# ------------------------------------------------------------------ scenarios
def healthy(plan: mm.Plan, seed: int = 5, board: mm.Board | None = None, ty: int = ADC, ref: int = 2) -> Converter:
    """One power-up of the tile model, loaded into the registers.

    Tile `ref` makes the sample clock with its PLL and passes it to the others, as the open design
    does, so it is the only tile with a PLL capture to scan."""
    c = Converter(plan)
    r = mm.power_ups(plan, board, boots=1, seed=seed, ref=ref)
    for t in range(4):
        c.set_flags(ty, t, r.flags[t])
        c.set_marker(ty, t, r.count[0, t], r.loc[0, t])
    rng = np.random.default_rng(seed)
    # The tile PLL's oscillator: the lowest whole multiple of the sample rate that fits its range on Gen 3
    # (PG269: 8.5 to 13.2 GHz for the ADC tiles, output divider 2, 3, 4, 6, 8 and on). 12 GHz for 4000 MSPS.
    vco = mm.Plan("vco", next(m * plan.fs for m in (2, 3, 4, 6, 8) if 8500 <= m * plan.fs <= 13200), 1, 1, plan.sysref)
    narrow = mm.Board(sampler_ps=12.0)  # ASSUMED, like the rest of mm.Board
    c.set_flags(ty, ref, mm.scan_flags(vco, narrow, ref, rng), pll=True)
    c.s.scan_pll[ty][ref] = 1
    return c


def no_pl_sysref(c):
    c.s.pl_sysref_alive = 0
    c.s.freq_done = 0


def no_analog_sysref(c):
    """No edges reach the samplers: every flag reads 0 at every code, and no marker ever arrives."""
    for t in range(4):
        c.set_flags(ADC, t, [0] * 128)
        c.set_flags(ADC, t, [0] * 128, pll=True)
        c.s.done[ADC][t] = 0
        c.set_marker(ADC, t, 0, 0)


def noisy_sysref(c):
    """Jitter so large that no run of 5 clean codes is left on tile 1."""
    rng = np.random.default_rng(3)
    f = rng.integers(0, 4, 128)
    f[::4] = 3
    c.set_flags(ADC, 1, f)


def converter_0_off(c):
    c.s.block0[ADC][2] = 0


def tile_stopped(c):
    c.s.tile_state[ADC][3] = 6


def not_built_for_mts(c):
    c.s.mts_enabled[ADC][2] = 0


def flickering_pl_sysref(c):
    """FIFO 2 of tile 1 was marked by a SYSREF edge that the fabric caught one clock later."""
    s = c.s
    c.set_marker(ADC, 1, s.count[ADC][1][0] + 1, s.loc[ADC][1][0], fifo=2)


def far_apart(c):
    """Tile 3 holds five words more than tile 0: more than 31 samples of delay can make up."""
    s = c.s
    for t in range(4):
        c.set_marker(ADC, t, s.count[ADC][0][0] + (5 if t == 3 else 0), 0)


FAULTS = {
    "no-pl-sysref": (no_pl_sysref, -1),
    "no-analog-sysref": (no_analog_sysref, -1),
    "noisy-sysref": (noisy_sysref, -1),
    "converter-0-off": (converter_0_off, -1),
    "tile-stopped": (tile_stopped, -1),
    "not-built-for-mts": (not_built_for_mts, -1),
    "pl-sysref-flickers": (flickering_pl_sysref, -1),
    "tiles-far-apart": (far_apart, -1),
    "target-too-low": (lambda c: None, 80),
    "target-too-high": (lambda c: None, 160),
}


def run(fault: str | None, plan: mm.Plan, target: int, log: str, seed: int = 5):
    c = healthy(plan, seed)
    if fault:
        change, t = FAULTS[fault]
        change(c)
        target = t if target < 0 else target
    return c, *c.sync(ref=2, target=target, log=log)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", choices=mm.PLANS, default="open")
    ap.add_argument("--fault", choices=FAULTS)
    ap.add_argument("--faults", action="store_true", help="run every fault and print its status and first message")
    ap.add_argument("--target", type=int, default=-1, help="target latency, T1")
    ap.add_argument("--log", choices=LEVELS, default="info")
    ap.add_argument("--seed", type=int, default=5)
    a = ap.parse_args(argv)
    plan = mm.PLANS[a.plan]
    if a.faults:
        for name in FAULTS:
            _, status, _, text = run(name, plan, -1, "error")
            lines = [ln.replace("metal: error:", "").strip() for ln in text.splitlines()]
            first = next((ln for ln in lines if ln), "")
            print(f"{name:20s} {status:5d}  {explain(status)}\n{'':28s}{first}")
        return 0
    _, status, cfg, text = run(a.fault, plan, a.target, a.log, a.seed)
    print(text, end="")
    print(f"\nreturn code {status}: {explain(status)}")
    for t in range(4):
        print(f"ADC{t}: Latency {cfg.Latency[t]:4d}   Offset {cfg.Offset[t]:3d}   T1 code {cfg.DTC_Set_T1.DTC_Code[t]:3d}"
              f"   windows {cfg.DTC_Set_T1.Num_Windows[t]}   longest run of 3s {cfg.DTC_Set_T1.Max_Overlap[t]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
