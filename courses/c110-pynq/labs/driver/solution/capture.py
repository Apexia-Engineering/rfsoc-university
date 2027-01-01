# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 6 exercise, reference answer."""
import numpy as np

try:
    from pynq import DefaultHierarchy, DefaultIP, allocate
except ImportError:
    from fakehw import DefaultHierarchy, DefaultIP, allocate

SAMPLES_PER_BEAT = 8


class PacketGenerator(DefaultIP):
    """Sends one packet of `beats` beats for each rising edge of its transfer bit."""

    bindto = ["xilinx.com:ip:packet_generator:1.0"]

    @property
    def beats(self):
        return self.read(0x00)

    @beats.setter
    def beats(self, n):
        if not 2 <= n <= 4096:
            raise ValueError(f"{n} beats: the packet generator takes 2 to 4096")
        self.write(0x00, int(n))

    def send(self):
        self.write(0x04, 0)
        self.write(0x04, 1)


class Capture(DefaultHierarchy):
    """A hierarchy that holds axi_dma and packet_generator, whatever it is called."""

    @staticmethod
    def checkhierarchy(description):
        return "axi_dma" in description["ip"] and "packet_generator" in description["ip"]

    def transfer(self, n):
        beats = -(-n // SAMPLES_PER_BEAT)
        self.packet_generator.beats = beats
        buf = allocate(shape=(beats * SAMPLES_PER_BEAT,), dtype=np.int16)
        try:
            channel = self.axi_dma.recvchannel
            channel.transfer(buf)
            self.packet_generator.send()
            channel.wait()
            if channel.transferred != buf.nbytes:
                raise RuntimeError(f"asked for {buf.nbytes} bytes, received {channel.transferred}: samples were lost")
            return np.array(buf[:n], subok=False)
        finally:
            buf.freebuffer()
