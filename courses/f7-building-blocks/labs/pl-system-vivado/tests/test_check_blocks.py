# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""check_blocks.py against stand-ins for the hardware: healthy ones, and ones with typical faults."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_blocks as cb  # noqa: E402


class Channel:
    def __init__(self, wires: dict, stuck: int = 0):
        self.wires, self.stuck = wires, stuck

    def write(self, val: int, mask: int) -> None:
        self.wires["v"] = (val & mask) | self.stuck

    def read(self) -> int:
        return self.wires.get("v", 0)


class Gpio:
    def __init__(self, stuck: int = 0):
        wires: dict = {}
        self.channel1, self.channel2 = Channel(wires, stuck), Channel(wires)


class Bram:
    def __init__(self, lines: int = 0xFFFF):
        self.mem: dict[int, int] = {}
        self.lines = lines

    def write(self, at: int, v: int) -> None:
        self.mem[at & self.lines] = v

    def read(self, at: int) -> int:
        return self.mem[at & self.lines]


class Buffer(np.ndarray):
    """What the processor sees is this array. What the DMA sees is `ddr`."""

    def flush(self) -> None:
        self.ddr[:] = np.asarray(self)

    def invalidate(self) -> None:
        self[:] = self.ddr

    def freebuffer(self) -> None:
        pass


def allocate(n: int, t: str) -> Buffer:
    b = np.zeros(n, t).view(Buffer)
    b.ddr = np.zeros(n, t)
    return b


class Half:
    def __init__(self, dma):
        self.dma, self.idle, self.buf = dma, True, None

    def wait(self) -> None:
        assert self.idle


class Recv(Half):
    def transfer(self, buf) -> None:
        self.buf, self.idle = buf, False


class Send(Half):
    def transfer(self, buf) -> None:
        rx = self.dma.recvchannel
        assert not rx.idle, "the sender was started before the receiver"
        rx.buf.ddr[:] = buf.ddr
        if self.dma.lose is not None:
            rx.buf.ddr[self.dma.lose :] = np.roll(rx.buf.ddr, -1)[self.dma.lose :]
        rx.idle = self.dma.tlast


class Dma:
    def __init__(self, tlast: bool = True, lose: int | None = None):
        self.tlast, self.lose = tlast, lose
        self.recvchannel, self.sendchannel = Recv(self), Send(self)


def test_healthy() -> None:
    assert "all back" in cb.check_gpio(Gpio())
    assert "8192 words" in cb.check_bram(Bram())
    assert "65536 bytes" in cb.check_dma(Dma(), allocate, 65536)


def test_a_stuck_wire() -> None:
    with pytest.raises(RuntimeError, match="wrote 0x00000000, the wires read 0x00000100"):
        cb.check_gpio(Gpio(stuck=0x100))


def test_a_dead_address_line() -> None:
    with pytest.raises(RuntimeError, match="offset 0x0000 holds 0xB0004000"):
        cb.check_bram(Bram(lines=0xFFFF & ~0x4000))


def test_no_tlast() -> None:
    with pytest.raises(RuntimeError, match="TLAST"):
        cb.check_dma(Dma(tlast=False), allocate, 4096, timeout=0.05)


def test_a_lost_word() -> None:
    with pytest.raises(RuntimeError, match="word 100 is 0x00000065"):
        cb.check_dma(Dma(lose=100), allocate, 4096)
