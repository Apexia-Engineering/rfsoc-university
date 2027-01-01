# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The worked example of module 6: a driver for the base overlay's amplitude controller.

    0x00 enable, bit 0
    0x04 amplitude: bits 15 to 0 for I, bits 31 to 16 for Q, 0x7FFF is full scale

The DAC's mixer turns the constant this block sends into a tone. PYNQ's image has its own driver
for the block. This one speaks in dBFS, refuses what the hardware cannot do, and turns the tone off
when you are done.
"""
import math

try:
    from pynq import DefaultIP
except ImportError:
    from fakehw import DefaultIP

ENABLE, AMPLITUDE = 0x00, 0x04
FULL_SCALE = 0x7FFF


class ToneLevel(DefaultIP):
    """The level of a transmitter's tone. Use it in a `with` block, and it always ends up off."""

    bindto = ["xilinx.com:ip:amplitude_controller:1.0"]

    @property
    def dbfs(self):
        """Level of I (and of Q) in dBFS, read from the hardware. -inf when it is off."""
        code = self.read(AMPLITUDE) & 0xFFFF
        if not self.read(ENABLE) & 1 or code == 0:
            return -math.inf
        return 20 * math.log10(code / FULL_SCALE)

    @dbfs.setter
    def dbfs(self, level):
        if not -90 <= level <= 0:
            raise ValueError(f"{level} dBFS: use -90 to 0")
        code = round(10 ** (level / 20) * FULL_SCALE)
        self.write(AMPLITUDE, code << 16 | code)
        self.write(ENABLE, 1)

    def off(self):
        self.write(ENABLE, 0)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.off()
