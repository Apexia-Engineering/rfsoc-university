# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A memory-mapped bus, and an MMIO class with the same calls and checks as pynq.MMIO."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np


class FakeHardwareError(Exception):
    """The program did something whose result the product guide leaves undefined."""


class BusError(FakeHardwareError):
    """An access no block answers. On a board: a crashed process, or a board that stops responding."""


class SimTimeout(FakeHardwareError):
    """The code is still polling after the bus access budget. On a board it would hang."""


class Block:
    """One peripheral. Subclasses implement read32 and write32, and may use advance."""

    bus: "Bus | None" = None

    def read32(self, offset: int) -> int:
        raise NotImplementedError

    def write32(self, offset: int, value: int) -> None:
        raise NotImplementedError

    def advance(self, cycles: int) -> None:
        """The fabric clock ticked this many times."""


class Bus:
    """Blocks at addresses, a clock that runs only while somebody uses the bus, and an access budget.

    Every read costs READ_CYCLES of fabric time and every write WRITE_CYCLES, so a polling loop
    lets a transfer finish and a wait for something that never comes ends in SimTimeout.
    """

    READ_CYCLES = 30
    WRITE_CYCLES = 15

    def __init__(self, budget: int = 50_000):
        self.windows: list[tuple[int, int, Block]] = []
        self.budget = budget
        self.reads = self.writes = 0
        self.now = 0
        self.log: list[tuple[str, int, int]] | None = None
        self._events: list[tuple[int, Callable[[], None]]] = []

    def attach(self, base: int, size: int, block: Block) -> Block:
        for b, s, other in self.windows:
            if base < b + s and b < base + size:
                raise ValueError(f"0x{base:08X} overlaps {type(other).__name__} at 0x{b:08X}")
        self.windows.append((base, size, block))
        block.bus = self
        return block

    def after(self, cycles: int, action: Callable[[], None]) -> None:
        """Run `action` when the clock has advanced this far: a button press, a packet arriving."""
        self._events.append((self.now + cycles, action))

    def tick(self, cycles: int = 1) -> None:
        end = self.now + cycles
        while True:
            due = [e for e in self._events if e[0] <= end]
            stop = min((e[0] for e in due), default=end)
            step = max(stop - self.now, 0)
            self.now += step
            for _, _, block in self.windows:
                block.advance(step)
            if not due:
                return
            first = min(due, key=lambda e: e[0])
            self._events.remove(first)
            first[1]()

    def _find(self, address: int) -> tuple[Block, int]:
        for base, size, block in self.windows:
            if base <= address < base + size:
                return block, address - base
        raise BusError(f"nothing answers at 0x{address:08X}")

    def _spend(self) -> None:
        if self.reads + self.writes >= self.budget:
            raise SimTimeout(f"{self.budget} bus accesses and still polling: on a board this loop would hang")

    def read32(self, address: int) -> int:
        self._spend()
        self.reads += 1
        block, offset = self._find(address)
        self.tick(self.READ_CYCLES)
        value = block.read32(offset) & 0xFFFFFFFF
        if self.log is not None:
            self.log.append(("R", address, value))
        return value

    def write32(self, address: int, value: int) -> None:
        self._spend()
        self.writes += 1
        block, offset = self._find(address)
        value = int(value) & 0xFFFFFFFF
        if self.log is not None:
            self.log.append(("W", address, value))
        block.write32(offset, value)
        self.tick(self.WRITE_CYCLES)


class RegisterWindow:
    """What pynq.MMIO.array is on a board: the registers as a row of 32-bit words."""

    def __init__(self, bus: Bus, base: int, words: int):
        self._bus, self._base, self._words = bus, base, words

    def __len__(self) -> int:
        return self._words

    def _check(self, i: int) -> int:
        if not 0 <= i < self._words:
            raise IndexError(f"index {i} is out of bounds for axis 0 with size {self._words}")
        return i

    def __getitem__(self, i):
        if isinstance(i, slice):
            return np.array([self[k] for k in range(*i.indices(self._words))], dtype=np.uint32)
        return np.uint32(self._bus.read32(self._base + 4 * self._check(int(i))))

    def __setitem__(self, i, value) -> None:
        if isinstance(i, slice):
            where = range(*i.indices(self._words))
            for k, v in zip(where, np.broadcast_to(np.asarray(value), len(where)), strict=True):
                self[k] = int(v)
        else:
            self._bus.write32(self._base + 4 * self._check(int(i)), int(value))


class MMIO:
    """The calls of pynq.MMIO, with the same argument checks and the same messages."""

    def __init__(self, base_addr: int, length: int = 4, device: Bus | None = None):
        if base_addr < 0 or length < 0:
            raise ValueError("Base address or length cannot be negative.")
        if device is None:
            from .machine import Machine

            device = Machine.active().bus
        self.base_addr, self.length, self.device = base_addr, length, device
        self.array = RegisterWindow(device, base_addr, length // 4)

    def read(self, offset: int = 0, length: int = 4, word_order: str = "little") -> int:
        if length not in (1, 2, 4, 8):
            raise ValueError("MMIO currently only supports 1, 2, 4 and 8-byte reads.")
        if offset < 0:
            raise ValueError("Offset cannot be negative.")
        if offset % 4:
            raise MemoryError("Unaligned read: offset must be multiple of 4.")
        first = int(self.array[offset >> 2])
        if length == 8:
            second = int(self.array[(offset >> 2) + 1])
            low, high = (first, second) if word_order == "little" else (second, first)
            return (high << 32) + low
        return first & ((1 << (8 * length)) - 1)

    def write(self, offset: int, data: int | bytes) -> None:
        if offset < 0:
            raise ValueError("Offset cannot be negative.")
        if offset % 4:
            raise MemoryError("Unaligned write: offset must be multiple of 4.")
        if type(data) is int:
            self.array[offset >> 2] = data
        elif type(data) is bytes:
            if len(data) % 4:
                raise MemoryError("Unaligned write: data length must be multiple of 4.")
            for i, word in enumerate(np.frombuffer(data, np.uint32)):
                self.array[(offset >> 2) + i] = int(word)
        else:
            raise ValueError("Data type must be int or bytes.")
