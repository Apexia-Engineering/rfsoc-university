# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The capture driver against the model in fake_hw.py: one good capture, then every way it goes wrong."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / "tests")]

from fake_hw import Dma, Packetizer  # noqa: E402
from rfsocu_capture import Capture, CaptureError  # noqa: E402


class Clock:
    """Time that moves only when someone looks, so a timeout costs the test nothing."""
    t = 0.0

    def __call__(self):
        self.t += 0.01
        return self.t


def rig(fault=None):
    gpio = Packetizer(fault)
    dma = Dma(gpio)
    return gpio, dma, Capture(gpio, dma, lambda shape, dtype: np.zeros(shape, dtype), clock=Clock())


def test_samples_arrive_in_order_and_scaled():
    gpio, dma, cap = rig()
    raw = cap.capture_raw(4096)
    first = int(raw[0, 0])
    assert raw.shape == (4096, 2) and np.array_equal(raw[:, 0], first + np.arange(4096))
    x = cap.capture(4096)
    assert x.dtype == np.complex64
    first = round(float(x[0].real) * 32768)
    assert np.allclose(x.real, (first + np.arange(4096)) / 32768) and np.allclose(x.imag, -x.real)
    assert dma.recvchannel.invalidated == 2, "the cache must be invalidated on every capture"


def test_length_is_written_before_the_start_bit_changes():
    gpio, _, cap = rig()
    cap.capture_raw(64)
    cap.capture_raw(128)
    a, b, c, d = gpio.writes
    assert [w & 0xFFFFFF for w in gpio.writes] == [16, 16, 32, 32]
    assert (a >> 31, b >> 31, c >> 31, d >> 31) == (0, 1, 1, 0)


def test_each_capture_asks_for_one_packet_and_gets_that_one():
    """Short captures, one after another: each record must have been taken after it was asked for.

    The trap is the start bit. An AXI GPIO reads back 0 for its outputs, so a driver that reads the
    control word to find the next value of `start` is right once, and asks for two packets after that."""
    gpio, _, cap = rig()
    for k in range(1, 9):
        raw = cap.capture_raw(1024)
        assert gpio.packets == k, f"capture {k} started {gpio.packets - k + 1} packets"
        assert raw[0, 0] == gpio.starts[-1] & 0x7FFF, f"capture {k} returned an older packet"
        assert not gpio.pending, "a packet was left in the FIFO for the next capture to find"


def test_the_demonstration_on_the_page_shows_the_fault(capsys, monkeypatch):
    """`make queue` prints what module 9 shows: 15 packets for 8 captures, and the fixed driver's 8."""
    import old_packets
    for args, says in (([], "packets started: 15, still in the FIFO: 7"), (["--fixed"], "packets started: 8, still in the FIFO: 0")):
        monkeypatch.setattr(sys, "argv", ["old_packets.py", *args])
        old_packets.main()
        assert says in capsys.readouterr().out


def test_a_new_driver_object_knows_the_start_bit():
    """After a kernel restart the hardware still holds start = 1, and the new object must see that."""
    gpio, dma, cap = rig()
    cap.capture_raw(64)
    again = Capture(gpio, dma, lambda shape, dtype: np.zeros(shape, dtype), clock=Clock())
    again.capture_raw(64)
    assert gpio.packets == 2 and not gpio.pending


@pytest.mark.parametrize(("fault", "says"), [
    ("early", "TLAST came early: 2048 bytes of 4096"),
    ("late", "longer than the buffer"),
    ("never", "no TLAST reached the DMA"),
    ("silent", "no samples reached the packetizer"),
    ("dead", "the packetizer never started"),
    ("stalls", "the packet stopped after 128 of 256 beats"),
    ("lost", "beats were lost"),
    ("gap", "had no sample"),
])
def test_every_fault_is_named(fault, says):
    _, _, cap = rig(fault)
    with pytest.raises(CaptureError, match=says):
        cap.capture(1024)


@pytest.mark.parametrize("fault", ["early", "late", "never", "lost", "gap"])
def test_the_next_capture_works(fault):
    """An error must leave the DMA ready, without a new overlay load."""
    gpio, _, cap = rig(fault)
    with pytest.raises(CaptureError):
        cap.capture(1024)
    gpio.fault = None
    gpio.pending.clear()
    assert len(cap.capture(1024)) == 1024


def test_an_abandoned_packet_does_not_reach_the_next_capture():
    """Ctrl-C after the start: the packetizer is busy and its packet is still in the FIFO."""
    gpio, dma, cap = rig()
    buf = np.zeros((1024, 2), np.int16)
    dma.recvchannel.transfer(buf)
    dma.write(0x30, 0x4)                        # the user resets the DMA by hand
    gpio.write(0x0, 256)
    gpio.write(0x0, 256 | 1 << 31)
    assert gpio.pending, "the old packet should be waiting"
    gpio.status |= 1 << 31
    drained = gpio.read

    def read(offset):
        if not gpio.pending:
            gpio.status &= ~(1 << 31)
        return drained(offset)
    gpio.read = read
    raw = cap.capture_raw(1024)
    assert raw[0, 0] == gpio.starts[-1] & 0x7FFF, "the capture starts with samples of the old packet"


@pytest.mark.parametrize("n", [0, 2, 1022, 1 << 24])
def test_bad_lengths_are_refused(n):
    _, _, cap = rig()
    with pytest.raises(ValueError):
        cap.capture(n)
