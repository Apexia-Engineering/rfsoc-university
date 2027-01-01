# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F1 module 6: capture_ctrl with DEPTH 16, checked by the memory it would have written."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb

import f1lab
from f1lab import settle, start, tick, uint

LAB = Path(__file__).resolve().parent.parent
DEPTH = 16
STATES = ["IDLE", "ARMED", "CAPTURE", "DONE"]
QUIET = dict(arm=0, trig=0, valid=0)


class Watch:
    """Steps the clock, records every write, and counts which state followed which."""

    def __init__(self, dut):
        self.dut, self.writes, self.moves, self.clock = dut, [], {}, 0

    async def step(self, **inputs) -> bool:
        """One clock with these inputs, all others low. Returns True if a sample was written."""
        d = self.dut
        await settle(d, **{**QUIET, **inputs})
        before, wrote = uint(d.state), bool(uint(d.we))
        if wrote:
            self.writes.append((uint(d.addr), self.clock))
        await tick(d)
        move = (STATES[before], STATES[uint(d.state)])
        self.moves[move] = self.moves.get(move, 0) + 1
        self.clock += 1
        return wrote

    async def capture(self, rng: random.Random, busy: float) -> None:
        """Wait, trigger, feed samples until done, and check what went where."""
        for _ in range(rng.randrange(4)):
            assert not await self.step(valid=1), "wrote a sample before the trigger"
        assert not await self.step(trig=1, valid=1), "the sample that arrives with the trigger is not stored"
        self.writes, offered = [], []
        for _ in range(40 * DEPTH):
            if uint(self.dut.done):
                break
            v = int(rng.random() < busy)
            if v:
                offered.append(self.clock)
            await self.step(valid=v, trig=rng.randrange(2), arm=rng.randrange(2))
        assert uint(self.dut.done) == 1, f"never finished: {len(self.writes)} samples written, {len(offered)} offered"
        where = [a for a, _ in self.writes]
        assert len(where) == DEPTH, f"{len(where)} samples written, expected {DEPTH}"
        assert where == list(range(DEPTH)), f"addresses {where}"
        assert [t for _, t in self.writes] == offered[:DEPTH], "a valid sample was skipped"

    def report(self) -> str:
        return "".join(f"\n{a:8} -> {b:8}{n:6}" for (a, b), n in sorted(self.moves.items()) if a != b)


@cocotb.test()
async def one_capture(dut):
    """Arm, trigger, and take 16 samples with a sample in every clock."""
    w = Watch(dut)
    await start(dut, **QUIET)
    for _ in range(5):
        await w.step(trig=1, valid=1)
    assert not w.writes, "wrote a sample without being armed"
    await w.step(arm=1)
    await w.capture(random.Random(6), busy=1.0)
    for _ in range(5):
        assert not await w.step(valid=1, trig=1), "wrote a sample after the capture was finished"
        assert uint(dut.done) == 1, "done must stay high until the next arm"
    dut._log.info("state changes seen:%s", w.report())


@cocotb.test()
async def many_captures(dut):
    """30 captures in a row, armed again from DONE, with gaps in valid."""
    w, rng = Watch(dut), random.Random(66)
    await start(dut, **QUIET)
    for _ in range(30):
        await w.step(arm=1)
        assert uint(dut.done) == 0, "arm must clear done at once"
        await w.capture(rng, busy=rng.choice([1.0, 0.5, 0.1]))
    dut._log.info("state changes seen:%s", w.report())
    assert ("DONE", "ARMED") in w.moves


@cocotb.test()
async def reset_from_every_state(dut):
    """Reset must lead back to IDLE and address 0 from anywhere."""
    w = Watch(dut)
    await start(dut, **QUIET)
    for path in ([], [dict(arm=1)], [dict(arm=1), dict(trig=1)] + [dict(valid=1)] * 5,
                 [dict(arm=1), dict(trig=1)] + [dict(valid=1)] * DEPTH):
        for inputs in path:
            await w.step(**inputs)
        await tick(dut, rst=1, **QUIET)
        dut.rst.value = 0
        assert STATES[uint(dut.state)] == "IDLE" and uint(dut.done) == 0
        await w.step(arm=1)
        await w.capture(random.Random(1), busy=0.7)


def test_capture_ctrl() -> None:
    f1lab.run(LAB, ["capture_ctrl.sv"], "capture_ctrl", "test_capture_fsm", parameters={"DEPTH": DEPTH})
