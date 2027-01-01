# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""DRAM the DMA can reach, and buffers that can go stale.

An uncached buffer is a window onto the DRAM, which is what pynq.allocate gives on the board by
default. A cached buffer is the processor's own copy: the DMA sees what you wrote only after
flush(), and you see what the DMA wrote only after invalidate(). A real cache also writes lines
back and drops them when it likes, so on a board part of the data is often right.
"""
from __future__ import annotations

import numpy as np

LINE = 64  # bytes in one cache line of a Cortex-A53


class Dram:
    def __init__(self, base: int = 0x1000_0000, size: int = 1 << 20, fill: int = 0):
        self.base, self.size = base, size
        self.mem = np.full(size, fill, dtype=np.uint8)
        self._next = 0

    def contains(self, address: int, nbytes: int) -> bool:
        return self.base <= address and address + nbytes <= self.base + self.size

    def write(self, address: int, data: bytes) -> None:
        i = address - self.base
        self.mem[i : i + len(data)] = np.frombuffer(data, np.uint8)

    def read(self, address: int, nbytes: int) -> bytes:
        i = address - self.base
        return self.mem[i : i + nbytes].tobytes()

    def allocate(self, shape, dtype="u4", cacheable: int = 0) -> "Buffer":
        dtype = np.dtype(dtype)
        count = int(np.prod(shape))
        nbytes = count * dtype.itemsize
        if self._next + nbytes > self.size:
            raise MemoryError(f"the fake DRAM has {self.size - self._next} bytes left, not {nbytes}")
        where = self._next
        self._next += -(-max(nbytes, 1) // 4096) * 4096  # whole pages, like the kernel
        home = self.mem[where : where + nbytes]
        raw = home.copy() if cacheable else home
        buf = raw.view(dtype).reshape(shape).view(Buffer)
        buf._dram, buf._cached = self, bool(cacheable)
        buf._phys0, buf._virt0 = self.base + where, buf.virtual_address
        return buf


class Buffer(np.ndarray):
    """The parts of pynq.PynqBuffer that a driver uses."""

    def __array_finalize__(self, obj) -> None:
        for name in ("_dram", "_cached", "_phys0", "_virt0"):
            setattr(self, name, getattr(obj, name, None))

    @property
    def virtual_address(self) -> int:
        return self.__array_interface__["data"][0]

    @property
    def physical_address(self) -> int:
        return self._phys0 + self.virtual_address - self._virt0

    device_address = physical_address

    def flush(self) -> None:
        """Processor's copy to DRAM: do it before the hardware reads."""
        if self._cached:
            self._dram.write(self.physical_address, self.tobytes())

    def invalidate(self) -> None:
        """Drop the processor's copy: do it after the hardware writes."""
        if self._cached:
            fresh = np.frombuffer(self._dram.read(self.physical_address, self.nbytes), np.uint8)
            self.view(np.ndarray).reshape(-1).view(np.uint8)[:] = fresh

    sync_to_device = flush
    sync_from_device = invalidate

    def evict(self, lines) -> None:
        """Refresh only these cache lines: what a real cache does by chance."""
        flat = self.view(np.ndarray).reshape(-1).view(np.uint8)
        fresh = np.frombuffer(self._dram.read(self.physical_address, self.nbytes), np.uint8)
        for n in lines:
            flat[n * LINE : (n + 1) * LINE] = fresh[n * LINE : (n + 1) * LINE]

    def freebuffer(self) -> None:
        self._dram = None
