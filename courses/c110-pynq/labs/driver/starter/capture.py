# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 6 exercise: drivers for the capture path of example.hwh.

    capture/packet_generator --128-bit stream--> capture/axi_dma --> DRAM

Eight 16-bit samples make one 128-bit beat. The same file runs on the fake hardware and, with an
overlay that has these two blocks in one hierarchy, on the board.
"""
import numpy as np

try:
    from pynq import DefaultHierarchy, DefaultIP, allocate
except ImportError:
    from fakehw import DefaultHierarchy, DefaultIP, allocate

SAMPLES_PER_BEAT = 8


class PacketGenerator(DefaultIP):
    """Sends one packet of `beats` beats for each rising edge of its transfer bit.

    0x00 packetsize, in beats, 2 to 4096
    0x04 transfer, bit 0

    1. Bind the class to the IP: its type is in example.hwh.
    """

    @property
    def beats(self):
        raise NotImplementedError

    @beats.setter
    def beats(self, n):
        # 2. ValueError outside 2 to 4096
        raise NotImplementedError

    def send(self):
        # 3. A rising edge, whatever the bit was before. Leave it at 1: the block waits for the
        #    start of its next frame, and lowering the bit too early cancels the request.
        raise NotImplementedError


class Capture(DefaultHierarchy):
    """A hierarchy that holds axi_dma and packet_generator, whatever it is called."""

    @staticmethod
    def checkhierarchy(description):
        raise NotImplementedError

    def transfer(self, n):
        """Capture `n` samples and return them as an ordinary int16 NumPy array.

        - Round up to whole beats, and allocate() a buffer of int16 for them.
        - Arm the DMA before you ask for the packet: this source does not wait.
        - After wait(), compare recvchannel.transferred with the size of the buffer. If they
          differ, samples were lost on the way: RuntimeError with both numbers.
        - Return a copy of the first n samples, then free the buffer.
        """
        raise NotImplementedError
