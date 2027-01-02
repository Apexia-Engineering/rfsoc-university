# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 3 exercise: an LED driver and an interrupt-driven button driver for AXI GPIO.

The same classes run on the fake hardware (the tests) and on the board (see the lesson).
"""
try:
    from pynq import DefaultIP
except ImportError:
    from fakehw import DefaultIP

DATA, TRI = 0x000, 0x004          # channel 1
GIER, ISR, IER = 0x11C, 0x120, 0x128
GLOBAL_ENABLE = 1 << 31
CHANNEL_1 = 1 << 0


class Leds(DefaultIP):
    """Outputs on channel 1.

    Reading DATA gives 0 for an output pin, so the driver has to remember what it wrote. It also
    has to make the pins outputs: after configuration they are inputs unless the IP was built with
    All Outputs.
    """

    def __init__(self, description, width=4):
        super().__init__(description)
        self.width = width
        # 1. make the pins outputs   2. turn them all off   3. remember that
        raise NotImplementedError

    @property
    def value(self):
        """What was last written. Say in the docstring of your own drivers that this is memory, not hardware."""
        raise NotImplementedError

    def set(self, value):
        """Show `value` on the LEDs. ValueError if it needs more than `width` bits."""
        raise NotImplementedError


class Buttons(DefaultIP):
    """Inputs on channel 1 that interrupt on any change, through self.ip2intc_irpt."""

    def __init__(self, description):
        super().__init__(description)
        # Remember the level now, then enable the channel interrupt and the global one.
        raise NotImplementedError

    async def next_change(self):
        """Wait until the buttons differ from the last value returned, and return the new value.

        A loop, because an interrupt says "look", not "something changed":
        - read DATA; if it is new, remember it and return it;
        - otherwise await self.ip2intc_irpt.wait(), then clear the channel's bit in ISR.
        ISR is toggle-on-write. Writing 1 to a bit that is already 0 sets it, so read it first.
        """
        raise NotImplementedError

    def close(self):
        """Disable the interrupt at the source."""
        raise NotImplementedError
