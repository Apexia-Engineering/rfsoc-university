# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 4 exercise, reference answer."""
import time

CR, SR, DA, DA_MSB, LENGTH = 0x30, 0x34, 0x48, 0x4C, 0x58
RUN, RESET = 1 << 0, 1 << 2
HALTED, IDLE = 1 << 0, 1 << 1
ERRORS = {
    1 << 4: "internal error: the packet was longer than LENGTH, or LENGTH was 0",
    1 << 5: "slave error: the memory refused the access",
    1 << 6: "decode error: no memory at that address",
}


def decode(status):
    for bit, text in ERRORS.items():
        if status & bit:
            return text
    if status & HALTED:
        return "halted"
    if status & IDLE:
        return "idle"
    return "busy, waiting for data or for TLAST"


class Receiver:
    def __init__(self, ip, beat_bytes, max_bytes, clock=time.monotonic):
        self.ip, self.beat_bytes, self.max_bytes, self.clock = ip, beat_bytes, max_bytes, clock
        self._buf = None

    def reset(self):
        self.ip.write(CR, RESET)
        self.ip.write(CR, RUN)
        while self.ip.read(SR) & HALTED:
            pass
        self._buf = None

    def start(self, buf):
        if buf.nbytes > self.max_bytes:
            raise ValueError(f"{buf.nbytes} bytes is more than this DMA can move at once, {self.max_bytes}")
        if buf.physical_address % self.beat_bytes:
            raise ValueError(f"0x{buf.physical_address:X} is not a multiple of {self.beat_bytes} bytes")
        if self.ip.read(SR) & HALTED:
            self.reset()
        elif self._buf is not None:
            raise RuntimeError("the last transfer has not finished: wait() for it or reset()")
        self.ip.write(DA, buf.physical_address & 0xFFFFFFFF)
        self.ip.write(DA_MSB, buf.physical_address >> 32)
        self.ip.write(LENGTH, buf.nbytes)
        self._buf = buf

    def wait(self, timeout=1.0):
        end = self.clock() + timeout
        while True:
            status = self.ip.read(SR)
            if status & HALTED:
                raise RuntimeError(f"DMA {decode(status)} (status 0x{status:08X})")
            if status & IDLE:
                break
            if self.clock() > end:
                raise TimeoutError(f"DMA {decode(status)} (status 0x{status:08X})")
        self._buf.invalidate()
        self._buf = None
        return self.ip.read(LENGTH)
