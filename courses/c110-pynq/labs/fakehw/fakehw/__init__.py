# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fake hardware for the 110 labs.

Register blocks with the real register maps, a small DRAM with a cache you can forget to flush,
and the handful of names a PYNQ driver imports. A driver written against this layer uses the same
calls as on the board:

    try:
        from pynq import DefaultIP, allocate
    except ImportError:
        from fakehw import DefaultIP, allocate

It models what the product guides promise, one bus access at a time. It does not model timing
closure, analog behaviour or Linux. When the board disagrees with it, believe the board.
"""
from .bus import Block, Bus, BusError, FakeHardwareError, MMIO, SimTimeout
from .dma import AxiDma
from .dmadriver import DMA
from .driver import DefaultHierarchy, DefaultIP, FakeOverlay, UnsupportedConfiguration
from .gpio import AxiGpio
from .intc import AxiIntc, Interrupt
from .machine import Machine, allocate
from .memory import Buffer, Dram
from .regs import PacketGenerator, RegBlock

__all__ = [
    "AxiDma", "AxiGpio", "AxiIntc", "Block", "Buffer", "Bus", "BusError", "DMA", "DefaultHierarchy",
    "DefaultIP", "Dram", "FakeHardwareError", "FakeOverlay", "Interrupt", "MMIO", "Machine",
    "PacketGenerator", "RegBlock", "SimTimeout", "UnsupportedConfiguration", "allocate",
]
