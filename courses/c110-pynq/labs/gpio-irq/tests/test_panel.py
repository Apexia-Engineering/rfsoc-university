# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import asyncio
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / os.environ.get("C110_SRC", "starter")))
import fakehw as fh  # noqa: E402
import panel  # noqa: E402

LED, BTN, INTC = 0xA004_0000, 0xA003_0000, 0xA002_0000


def leds(tri=0xFFFFFFFF):
    m = fh.Machine(budget=5000)
    m.led = m.bus.attach(LED, 0x1000, fh.AxiGpio(4, interrupt=False, tri=tri))
    return m, panel.Leds({"phys_addr": LED, "addr_range": 0x1000, "device": m.bus})


def buttons(edge):
    m = fh.Machine(budget=5000)
    m.btn = m.bus.attach(BTN, 0x1000, fh.AxiGpio(5))
    m.intc = m.bus.attach(INTC, 0x1000, fh.AxiIntc([lambda: m.btn.irq], edge=edge))
    pin = {"ip2intc_irpt": {"intc": m.intc, "intc_base": INTC, "index": 0}}
    return m, panel.Buttons({"phys_addr": BTN, "addr_range": 0x1000, "device": m.bus, "interrupts": pin})


def test_leds_light_even_when_the_pins_start_as_inputs():
    m, drv = leds()
    drv.set(0b1010)
    assert m.led.pads == 0b1010  # what you would see, not what Python remembers
    assert drv.value == 0b1010
    assert drv.read(panel.DATA) == 0  # and the register still reads 0


def test_leds_refuse_a_value_that_does_not_fit():
    m, drv = leds()
    drv.set(3)
    with pytest.raises(ValueError):
        drv.set(16)
    assert m.led.pads == 3 and drv.value == 3


@pytest.mark.parametrize("edge", [0, 1], ids=["level", "edge"])
def test_every_change_is_seen_once(edge):
    """Press, release, press: three changes, on a controller input of either kind."""
    async def go():
        m, drv = buttons(edge)
        for k, pins in enumerate((1, 0, 4)):
            m.bus.after(4000 * (k + 1), lambda pins=pins: m.btn.drive(pins))
        seen = [await asyncio.wait_for(drv.next_change(), 5) for _ in range(3)]
        assert seen == [1, 0, 4]
        with pytest.raises(fh.SimTimeout):  # and a fourth wait waits, with no invented event
            await drv.next_change()

    asyncio.run(go())


@pytest.mark.parametrize("edge", [0, 1], ids=["level", "edge"])
def test_a_change_between_two_waits_is_not_lost(edge):
    async def go():
        m, drv = buttons(edge)
        m.bus.after(1000, lambda: m.btn.drive(1))
        assert await asyncio.wait_for(drv.next_change(), 5) == 1
        m.btn.drive(3)  # while the program is busy with something else
        m.bus.tick(50)
        assert await asyncio.wait_for(drv.next_change(), 5) == 3

    asyncio.run(go())


def test_the_source_is_cleared_and_not_set_by_accident():
    async def go():
        m, drv = buttons(0)
        m.bus.after(1000, lambda: m.btn.drive(1))
        await asyncio.wait_for(drv.next_change(), 5)
        m.bus.after(1000, lambda: m.btn.drive(0))
        await asyncio.wait_for(drv.next_change(), 5)
        with pytest.raises(fh.SimTimeout):
            await drv.next_change()
        assert m.btn.isr == 0
        drv.close()
        m.btn.drive(1)
        assert not m.btn.irq

    asyncio.run(go())


def test_the_four_symptoms():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from four_ways import run

    assert [len(run(edge, clears)) for edge in (False, True) for clears in (True, False)] == [6, 6, 4, 2]
    assert "button=1" in run(False, False)[-1] and "for ever" in run(True, False)[-1]
