# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 10: a scatter-gather ring against a model of the engine."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("F7_SRC", "work"))]

import ring  # noqa: E402
from engine import COMPLETE_BIT, CONTROL, NEXT, STATUS, Engine, Memory, SgError  # noqa: E402

BASE, N, SIZE = 0x7000_0000, 8, 4096
BUFFERS = [BASE + 0x1_0000 + i * SIZE for i in range(N)]


def setup() -> tuple[Memory, Engine, int]:
    mem = Memory(BASE, 1 << 17)
    tail = ring.build_ring(mem, BASE, BUFFERS, SIZE)
    eng = Engine(mem, BASE)
    eng.start(tail)
    return mem, eng, tail


def data(n: int, seed: int = 0) -> bytes:
    return random.Random(seed).randbytes(n)


def test_layout() -> None:
    mem, _, tail = setup()
    assert tail == BASE + 7 * 64
    assert mem.u64(BASE + NEXT) == BASE + 64
    assert mem.u64(tail + NEXT) == BASE, "the last descriptor must point back to the first"
    for i in range(N):
        assert mem.u32(BASE + 64 * i + CONTROL) == SIZE
        assert mem.u32(BASE + 64 * i + STATUS) == 0, f"descriptor {i}: the status word was not cleared"


def test_three_packets() -> None:
    """5,000 bytes need two buffers, 100 bytes need one and waste most of it, 4,096 fit exactly."""
    mem, eng, _ = setup()
    sent = [data(5000, 1), data(100, 2), data(4096, 3)]
    for p in sent:
        eng.receive(p)
    assert ring.packets(mem, BASE, N) == sent


def test_unfinished_packet_is_not_returned() -> None:
    mem, eng, _ = setup()
    eng.receive(data(200, 4))
    with pytest.raises(SgError):
        eng.receive(data(9 * SIZE, 5))  # larger than the whole ring
    assert ring.packets(mem, BASE, N) == [data(200, 4)]


def test_going_round_needs_recycling() -> None:
    """Without recycling, the engine meets a completed descriptor and halts. With it, it goes on."""
    mem, eng, tail = setup()
    for i in range(N):
        eng.receive(data(50, i))
    assert eng.idle
    eng.start(BASE)  # one more, without clearing its status
    with pytest.raises(SgError, match="stale"):
        eng.receive(b"x")
    mem, eng, tail = setup()
    for i in range(100):
        d = BASE + (i % N) * 64
        eng.receive(data(60, i))
        assert mem.u32(d + STATUS) & COMPLETE_BIT
        ring.recycle(mem, d)
        eng.start(d)  # the one just given back is the new end of the queue
