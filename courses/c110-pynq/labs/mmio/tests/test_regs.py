# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / os.environ.get("C110_SRC", "starter")))
import fakehw as fh  # noqa: E402
import regs  # noqa: E402

BASE = 0xA000_0000


def block(reg, decode=None):
    m = fh.Machine(budget=2000)
    m.block = m.bus.attach(BASE, 0x1000, fh.RegBlock(reg, decode))
    return m, fh.MMIO(BASE, 0x1000, m.bus)


def test_fields():
    assert regs.get_field(0x1002, 12, 1) == 1 and regs.get_field(0x1002, 0, 4) == 2
    assert regs.get_field(0xABCD1234, 16, 16) == 0xABCD
    assert regs.set_field(0xFFFFFFFF, 8, 8, 0) == 0xFFFF00FF
    assert regs.set_field(0, 28, 4, 15) == 0xF0000000


@pytest.mark.parametrize("value", [16, -1])
def test_a_value_that_does_not_fit_is_refused(value):
    with pytest.raises(ValueError):
        regs.set_field(0, 4, 4, value)


def test_update_keeps_the_neighbours_and_uses_two_accesses():
    m, r = block({0x8: 0x12345678})
    regs.update(r, 0x8, 8, 8, 0xAB)
    assert m.block.regs[0x8] == 0x1234AB78
    assert (m.bus.reads, m.bus.writes) == (1, 1)


def test_writable_bits():
    top, low = [0], [0]
    m, r = block({
        0x0: 7,                                                                       # all 32 bits
        0x4: (lambda: top[0] & 0xFFFF | 0xC0DE0000, lambda v: top.__setitem__(0, v)),  # low half
        0x8: (lambda: 0xFFFFFFFF, None),                                              # stuck at ones
        0xC: (lambda: 0x55555555, None),                                              # fools one pattern
        0x10: (lambda: low[0] | 1, lambda v: low.__setitem__(0, v)),                  # bit 0 stuck at 1
    })
    assert regs.writable_bits(r, 0x0) == 0xFFFFFFFF and m.block.regs[0] == 7
    assert regs.writable_bits(r, 0x4) == 0x0000FFFF
    assert regs.writable_bits(r, 0x8) == 0 and regs.writable_bits(r, 0xC) == 0
    assert regs.writable_bits(r, 0x20) == 0  # nothing there: an unused offset reads 0
    assert regs.writable_bits(r, 0x10) == 0xFFFFFFFE


def test_repeats_every():
    _, r = block({0: 1, 4: 2, 8: 3, 12: 4}, decode=16)
    assert regs.repeats_every(r, 0x0, 0x1000) == 16
    assert r.read(0) == 1
    _, r = block({0: 1, 4: 2}, decode=8)
    assert regs.repeats_every(r, 0x0, 0x1000) == 8
    _, r = block({0: 1, 4: 1, 8: 1})  # neighbours that happen to hold the same value are not mirrors
    assert regs.repeats_every(r, 0x0, 0x1000) is None


def test_the_base_overlay_packet_generator():
    sent = []
    m = fh.Machine(budget=2000)
    m.bus.attach(BASE, 0x1000, fh.PacketGenerator(sent.append))
    r = fh.MMIO(BASE, 0x1000, m.bus)
    assert regs.writable_bits(r, 0x8) == 0xFFFFFFFF  # every bit reads back, and no logic is connected
    assert regs.repeats_every(r, 0x0, 0x1000) == 16
    assert sent == []
