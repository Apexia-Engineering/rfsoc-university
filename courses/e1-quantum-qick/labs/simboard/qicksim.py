# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A stand-in for QickSoc, so that an unchanged QICK program runs on a laptop.

    from qick import QickConfig
    from simboard.qicksim import SimSoc
    from simboard.chip import Cable
    soc = SimSoc(Cable())
    prog = MyProgram(soc, reps=100, final_delay=10, cfg=cfg)
    iq = prog.acquire(soc)

The program is compiled by QICK itself, for a real firmware, so clock steps, rounding, range checks and warnings are
QICK's own. This file then reads the compiled program's list of pulses and triggers and plays it on the bench in
chip.py. It does not run the tProcessor's machine code: conditional jumps, register arithmetic, external memory and
multiplexed channels raise NotImplementedError. For a simulation of the firmware itself, see the QICK emulator.
"""
from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
from qick import QickConfig
from qick.asm_v2 import AveragerProgramV2

from .chip import Bench, Cable, Pulse, Qubit, Shot, Window

BOARD = Path(__file__).parent / "boards" / "rfsoc4x2_tprocv2.json"
IGNORED = {"SetReg", "WriteReg", "IncReg", "Wait", "OpenLoop", "CloseLoop", "End", "ConfigReadout", "Label"}


def at(raw: object, where: dict[str, int]) -> int:
    """The register value of a parameter at one point of the sweeps: what the board computes, step by step."""
    steps = getattr(raw, "steps", None) or {}
    return int(getattr(raw, "start", raw)) + sum(s["step"] * where[loop] for loop, s in steps.items())


def ticks(macro: object, where: dict[str, int]) -> int:
    """The time of a macro in tProcessor cycles. A swept time lives in a register, so ask the parameter instead."""
    t = macro.t_regs["t"]
    return at(macro.t_params["t"].raw_param if isinstance(t, str) else t, where) if t is not None else 0


def pulse_at(prog: AveragerProgramV2, ch: int, name: str, t0: float, where: dict[str, int]) -> Pulse:
    gen, pulse = prog.soccfg["gens"][ch], prog.pulses[name]
    spc, style = gen["samps_per_clk"], pulse.params["style"]
    f_clk, parts, dt = gen["f_fabric"], [], 1 / gen["f_fabric"]
    for k, w in enumerate(pulse.waveforms):
        gain, n = at(w.gain, where) / gen["maxv"], at(w.length, where)
        if style == "const":
            parts, dt = [np.array([gain], complex)], n / f_clk            # the sine itself, at `gain`
            continue
        if style == "flat_top" and k == 1:
            parts.append(np.full(n, gain, complex))
            continue
        if pulse.params.get("outsel", "product") != "product":
            raise NotImplementedError("only the product of envelope and sine is simulated")
        data = prog.envelopes[ch]["envs"][pulse.params["envelope"]]["data"]
        first = w.env * spc - prog.envelopes[ch]["envs"][pulse.params["envelope"]]["addr"]
        piece = data[first:first + n * spc].reshape(n, spc, 2).mean(1) / gen["maxv"]
        parts.append(gain / 2 * (piece[:, 0] + 1j * piece[:, 1]))         # envelope x sine keeps half
    w, fs = pulse.waveforms[0], gen["fs"]
    f = at(w.freq, where) * fs / 2 ** gen["b_dds"] % fs
    zone = prog.gen_chs[ch]["nqz"]
    f = min(f, fs - f) if zone == 1 else max(f, fs - f)
    return Pulse(ch, t0, f, np.concatenate(parts), dt, at(w.phase, where) * 360 / 2 ** gen["b_phase"])


def shots_of(prog: AveragerProgramV2) -> list[Shot]:
    """One Shot per point of the sweeps, in the order the board plays them."""
    loops = [(name, count) for name, count, before, after in prog.loops if name != "reps"]
    f_time = prog.tproccfg["f_time"]
    opens = [i for i, m in enumerate(prog.macro_list) if type(m).__name__ == "OpenLoop"]
    closes = [i for i, m in enumerate(prog.macro_list) if type(m).__name__ == "CloseLoop"]
    body, tuned = prog.macro_list[opens[-1] + 1:closes[0]], {}
    for m in prog.macro_list[:opens[-1]] + prog.macro_list[closes[0]:]:
        if type(m).__name__ == "ConfigReadout":
            tuned[m.ch] = m.name
        elif type(m).__name__ not in IGNORED | {"Delay"}:
            raise NotImplementedError(f"{type(m).__name__} outside the body is not simulated")
    shots = []
    for index in itertools.product(*(range(n) for _, n in loops)):
        where, now = dict(zip([n for n, _ in loops], index, strict=True)), 0
        pulses, windows, busy = [], [], {}
        for m in body:
            kind = type(m).__name__
            if kind == "Delay":
                now += ticks(m, where)
            elif kind == "ConfigReadout":
                tuned[m.ch] = m.name
            elif kind == "Pulse":
                p = pulse_at(prog, m.ch, m.name, (now + ticks(m, where)) / f_time, where)
                if p.t0 < busy.get(m.ch, -1.0):                           # a generator finishes before it starts again
                    p = Pulse(p.ch, busy[m.ch], p.freq, p.env, p.dt, p.phase)
                busy[m.ch] = p.end
                pulses.append(p)
            elif kind == "Trigger":
                for ro in m.ros:
                    cfg, rocfg = prog.ro_chs[ro], prog.soccfg["readouts"][ro]
                    w = prog.pulses[tuned[ro]].waveforms[0]
                    f = -at(w.freq, where) * rocfg["fs"] / 2 ** rocfg["b_dds"] % rocfg["fs"]
                    phase = at(w.phase, where) * 360 / 2 ** rocfg["b_phase"]
                    windows.append(Window(ro, (now + ticks(m, where)) / f_time, cfg["length"], f, phase))
            elif kind not in IGNORED:
                raise NotImplementedError(f"{kind} is not simulated")
        shots.append(Shot(tuple(pulses), tuple(windows), now / f_time))
    return shots


class SimSoc(QickConfig):
    """What a program needs from a board: its description, and somewhere to run."""

    def __init__(self, thing: Cable | Qubit | None = None, seed: int = 1, board: Path = BOARD,
                 wires: dict[int, tuple[int, ...]] | None = None) -> None:
        super().__init__(str(board))
        self.bench = Bench(thing or Cable(), wires or {0: (0,), 1: (1,)}, seed)
        self.prog: AveragerProgramV2 | None = None
        self._traces = False

    # The calls that QICK makes on a board. Most set up hardware that is not here.
    def _nothing(self, *_args: object, **_kw: object) -> None:
        """Hardware set-up that has no counterpart in the simulation."""

    start_src = stop_tproc = load_bin_program = set_nyquist = configure_readout = load_envelope = _nothing
    load_weights = config_avg = config_buf = reload_mem = clear_tproc_counter = prepare_round = cleanup_round = _nothing

    def enable_buf(self, _ch: int, enable_avg: bool = False, enable_buf: bool = False) -> None:
        self._traces = enable_buf

    def _play(self) -> dict[int, np.ndarray]:
        loops = [x[0] for x in self.prog.loops]
        inner = len(loops) > 1 and loops[-1] == "reps"
        data = self.bench.run(shots_of(self.prog), self.prog.reps, inner, self._traces)
        return dict(zip(self.prog.ro_chs, data, strict=True))

    def start_tproc(self) -> None:
        self._data = self._play()

    def get_tproc_counter(self, addr: int) -> int:
        return int(np.prod(self.prog.loop_dims))

    def get_decimated(self, ch: int, address: int, length: int) -> np.ndarray:
        return self._data[ch].reshape(-1, 2)[address:address + length]

    def get_accumulated(self, ch: int, address: int, length: int) -> np.ndarray:
        d = self._data[ch]
        return (d.sum(2) if self._traces else d).reshape(-1, 2)[address:address + length]

    def start_readout(self, _total: int, ch_list: list[int], **_kw: object) -> None:
        data = self._play()
        self._queue = [(len(data[ch_list[0]]), ([data[ch].reshape(-1, 2) for ch in ch_list], None))]

    def poll_data(self) -> list:
        queue, self._queue = self._queue, []
        return queue


_config_all = AveragerProgramV2.config_all


def _config_all_and_tell(self: AveragerProgramV2, soc: object, **kw: object) -> None:
    """A real board gets machine code. The simulated one also needs the program that it came from."""
    if isinstance(soc, SimSoc):
        soc.prog = self
    _config_all(self, soc, **kw)


AveragerProgramV2.config_all = _config_all_and_tell
