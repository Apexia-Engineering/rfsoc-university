# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 4 exercise: the receive (S2MM) channel of an AXI DMA, from its registers.

`ip` is the DMA's driver or MMIO: read(offset), write(offset, value). `buf` comes from allocate().
PYNQ's own driver does this job too. Yours adds what it leaves out: a timeout, the status in the
error message, and a reset after an error.
"""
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
    """Say what a status register value means.

    Return one of: an ERRORS text; "halted"; "idle"; "busy, waiting for data or for TLAST".
    Look for errors first: an error also halts the channel.
    """
    raise NotImplementedError


class Receiver:
    def __init__(self, ip, beat_bytes, max_bytes, clock=time.monotonic):
        self.ip, self.beat_bytes, self.max_bytes, self.clock = ip, beat_bytes, max_bytes, clock
        self._buf = None

    def reset(self):
        """Reset the engine, then set the run bit and wait until the channel is not halted."""
        raise NotImplementedError

    def start(self, buf):
        """Arm the channel: the whole buffer, one packet.

        1. ValueError if the buffer is larger than max_bytes, or its physical address is not a
           multiple of beat_bytes.
        2. If the channel is halted, reset() it. If it is busy, RuntimeError.
        3. Write the address, low word then high word. Write LENGTH last: that starts the transfer.
        """
        raise NotImplementedError

    def wait(self, timeout=1.0):
        """Return the number of bytes received.

        - Poll the status. On an error, RuntimeError with decode(status) in the message.
        - After `timeout` seconds by self.clock, TimeoutError with decode(status) in the message.
        - When idle, invalidate the buffer, and return LENGTH: what really arrived.
        """
        raise NotImplementedError
