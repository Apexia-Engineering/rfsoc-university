# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A spectrum core behind a UIO device, made of a file and a socket.

The register window is an ordinary file, so a driver can mmap() it. The interrupt side of a UIO
device is a socket that behaves like one: read() gives a 32-bit count, writing a 1 switches the
interrupt on, and it goes off by itself each time it fires. The line is level-sensitive and is
the same signal as STATUS bit 1, done, as in capstone/rtl/spectrum_core.v.
"""
from __future__ import annotations

import mmap
import os
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "capstone" / "model"))
import regs  # noqa: E402

WINDOW = 0x10000


class FakeCore:
    """results: one array of 4096 powers for each run, in order. The last one repeats.
    stray: an interrupt comes in at the start of each run, when there is no result yet."""

    def __init__(self, folder: Path, results, run_ms: float = 20.0, irq: bool = True, flags: int = 0, window: int = WINDOW,
                 stray: bool = False):
        self.path = Path(folder) / "registers"
        self.path.write_bytes(bytes(window))
        self.reg_fd = os.open(self.path, os.O_RDWR)
        self.mem = mmap.mmap(self.reg_fd, window)
        self.irq_fd, self.wire = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.wire.setblocking(False)
        self.results, self.run_ms, self.wired, self.flags = list(results), run_ms, irq, flags
        self.runs, self.count, self.enabled, self.done, self.until = 0, 0, True, False, None
        self.starts, self.stray, self.early = 0, stray, False
        self.put(regs.ID, regs.ID_VALUE)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def put(self, offset: int, value: int) -> None:
        struct.pack_into("<I", self.mem, offset, value)

    def get(self, offset: int) -> int:
        return struct.unpack_from("<I", self.mem, offset)[0]

    def _loop(self) -> None:
        while not self.stop.is_set():
            try:                                    # what the program wrote to the UIO file
                while True:
                    self.enabled = struct.unpack("<i", self.wire.recv(4))[0] != 0
            except (BlockingIOError, struct.error, ConnectionError):
                pass
            if self.get(regs.CTRL) & regs.CTRL_START and self.until is None:
                self.starts, self.early = self.starts + 1, self.stray     # before CTRL: a test looks at both
                self.put(regs.CTRL, 0)
                self.put(regs.STATUS, regs.STATUS_BUSY)
                self.mem[regs.POWER:regs.POWER + 32768] = bytes(32768)
                self.log2 = self.get(regs.AVG_LOG2)
                self.done, self.until = False, time.monotonic() + self.run_ms / 1000
            if self.until is not None and time.monotonic() >= self.until:
                power = np.asarray(self.results[min(self.runs, len(self.results) - 1)], dtype="<u8")
                self.mem[regs.POWER:regs.POWER + 32768] = power.tobytes()
                self.put(regs.FRAMES, 1 << self.log2)
                self.put(regs.PEAK_BIN, int(power.argmax()))
                self.put(regs.STATUS, regs.STATUS_DONE | self.flags)
                self.runs, self.done, self.until = self.runs + 1, True, None
            if (self.done or self.early) and self.enabled and self.wired:
                self.count, self.enabled, self.early = self.count + 1, False, False
                self.wire.send(struct.pack("<I", self.count))
            time.sleep(0.0002)

    def close(self) -> None:
        self.stop.set()
        self.thread.join()
        self.wire.close()
