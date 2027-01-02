# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / os.environ.get("C110_SRC", "starter")))
import fakehw as fh  # noqa: E402
import receiver  # noqa: E402

BASE, MAX = 0xA000_0000, (1 << 14) - 1


@pytest.fixture
def m():
    m = fh.Machine(budget=20_000)
    m.dma = m.bus.attach(BASE, 0x1000, fh.AxiDma(m.dram, length_width=14))
    m.rx = receiver.Receiver(fh.MMIO(BASE, 0x1000, m.bus), 16, MAX, clock=lambda: m.bus.now * 1e-8)
    return m


def ramp(n, start=0):
    return np.arange(start, start + n, dtype="i2")


def test_three_packets_in_a_row(m):
    buf = fh.allocate(512, "i2")
    for k in range(3):
        m.dma.feed(ramp(512, k))
        m.rx.start(buf)
        assert m.rx.wait() == 1024
        assert (buf == ramp(512, k)).all()


def test_length_is_written_last(m):
    m.bus.log = []
    m.rx.start(fh.allocate(64, "i2"))
    writes = [a - BASE for op, a, _ in m.bus.log if op == "W"]
    assert writes[-3:] == [receiver.DA, receiver.DA_MSB, receiver.LENGTH]


def test_a_short_packet_says_so(m):
    buf = fh.allocate(512, "i2")
    buf[:] = -1
    m.dma.feed(ramp(64))
    m.rx.start(buf)
    assert m.rx.wait() == 128
    assert (buf[:64] == ramp(64)).all() and (buf[64:] == -1).all()  # the rest is whatever was there


def test_no_tlast_times_out_with_a_reason(m):
    m.dma.feed(ramp(512), last=False)
    m.rx.start(fh.allocate(512, "i2"))
    with pytest.raises(TimeoutError, match="TLAST"):
        m.rx.wait(timeout=1e-4)
    with pytest.raises(RuntimeError):
        m.rx.start(fh.allocate(512, "i2"))  # it is still busy
    m.rx.reset()
    m.dma.feed(ramp(512, 5))
    buf = fh.allocate(512, "i2")
    m.rx.start(buf)
    assert m.rx.wait() == 1024 and buf[0] == 5


def test_a_long_packet_is_named_and_the_next_start_recovers(m):
    buf = fh.allocate(64, "i2")
    m.dma.feed(ramp(128))
    m.rx.start(buf)
    with pytest.raises(RuntimeError, match="longer than LENGTH"):
        m.rx.wait()
    m.rx.start(buf)
    m.dma.feed(ramp(64, 9))
    assert m.rx.wait() == 128 and buf[0] == 9


def test_a_cached_buffer_is_fresh_after_wait(m):
    buf = fh.allocate(64, "i2", cacheable=1)
    buf[:] = -1
    m.dma.feed(ramp(64))
    m.rx.start(buf)
    m.rx.wait()
    assert (buf == ramp(64)).all()


def test_bad_buffers_are_refused_before_the_hardware_sees_them(m):
    with pytest.raises(ValueError):
        m.rx.start(fh.allocate(MAX + 1, "u1"))
    with pytest.raises(ValueError):
        m.rx.start(fh.allocate(64, "i2")[1:])  # two bytes off a 16-byte boundary
    assert m.bus.writes == 0


def test_decode():
    assert receiver.decode(0x0000) == "busy, waiting for data or for TLAST"
    assert receiver.decode(0x1002) == "idle" and receiver.decode(0x0001) == "halted"
    assert "longer than LENGTH" in receiver.decode(0x4011) and "decode" in receiver.decode(0x4041)
