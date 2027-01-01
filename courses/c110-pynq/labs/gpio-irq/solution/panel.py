# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 3 exercise, reference answer."""
try:
    from pynq import DefaultIP
except ImportError:
    from fakehw import DefaultIP

DATA, TRI = 0x000, 0x004          # channel 1
GIER, ISR, IER = 0x11C, 0x120, 0x128
GLOBAL_ENABLE = 1 << 31
CHANNEL_1 = 1 << 0


class Leds(DefaultIP):
    """Outputs on channel 1. `value` is the driver's memory: the hardware reads back 0."""

    def __init__(self, description, width=4):
        super().__init__(description)
        self.width = width
        self.write(TRI, 0)
        self.set(0)

    @property
    def value(self):
        return self._value

    def set(self, value):
        if not 0 <= value < 1 << self.width:
            raise ValueError(f"{value} needs more than {self.width} bits")
        self.write(DATA, value)
        self._value = value


class Buttons(DefaultIP):
    """Inputs on channel 1 that interrupt on any change, through self.ip2intc_irpt."""

    def __init__(self, description):
        super().__init__(description)
        self._last = self.read(DATA)
        self.write(IER, CHANNEL_1)
        self.write(GIER, GLOBAL_ENABLE)

    async def next_change(self):
        while True:
            now = self.read(DATA)
            if now != self._last:
                self._last = now
                return now
            await self.ip2intc_irpt.wait()
            if self.read(ISR) & CHANNEL_1:
                self.write(ISR, CHANNEL_1)

    def close(self):
        self.write(GIER, 0)
        self.write(IER, 0)
