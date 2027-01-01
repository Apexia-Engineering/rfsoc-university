# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C110_SRC", "starter")))
import hwh  # noqa: E402

TEXT = (LAB / "example.hwh").read_text(encoding="utf-8")


@pytest.fixture
def root():
    return hwh.load(LAB / "example.hwh")


def test_ip_dict(root):
    ips = hwh.ip_dict(root)
    assert set(ips) == {"capture/axi_dma", "capture/packet_generator", "axi_intc_0", "btns_gpio", "leds_gpio"}
    dma = ips["capture/axi_dma"]
    assert dma["type"] == "xilinx.com:ip:axi_dma:7.1"
    assert (dma["phys_addr"], dma["addr_range"]) == (0xA0000000, 0x10000)
    assert dma["registers"]["S2MM_LENGTH"] == 0x58
    assert ips["capture/packet_generator"]["registers"] == {}


def test_interrupts(root):
    assert hwh.interrupt_pins(root) == {
        "capture/axi_dma/s2mm_introut": ("axi_intc_0", 0),
        "btns_gpio/ip2intc_irpt": ("axi_intc_0", 1),
    }


def test_the_address_comes_from_the_memory_map_not_from_the_block():
    """Move one block in the map only: that is what the processor sees."""
    moved = TEXT.replace('BASEVALUE="0xA0040000"', 'BASEVALUE="0xA0090000"').replace('HIGHVALUE="0xA004FFFF"', 'HIGHVALUE="0xA0097FFF"')
    led = hwh.ip_dict(ElementTree.fromstring(moved.encode()))["leds_gpio"]
    assert (led["phys_addr"], led["addr_range"]) == (0xA0090000, 0x8000)


def test_in10_comes_after_in2(root):
    """A concat with twelve inputs, listed out of order. Sorted as text, In10 would come before In2."""
    concat = next(m for m in root.iter("MODULE") if m.get("MODTYPE") == "xlconcat")
    many = ElementTree.SubElement(root.find("MODULES"), "MODULE", FULLNAME="/many", INSTANCE="many", MODTYPE="many")
    outs = ElementTree.SubElement(many, "PORTS")
    for k in (11, 2, 10, 3, 4, 5, 6, 7, 8, 9):
        ElementTree.SubElement(concat.find("PORTS"), "PORT", DIR="I", NAME=f"In{k}", SIGNAME=f"extra_{k}")
        ElementTree.SubElement(outs, "PORT", DIR="O", NAME=f"irq{k}", SIGNAME=f"extra_{k}")
    pins = hwh.interrupt_pins(root)
    assert [pins[f"many/irq{k}"][1] for k in range(2, 12)] == list(range(2, 12))


def test_a_wide_concat_input_shifts_the_ones_after_it():
    """Make In0 three bits wide: the buttons move from input 1 to input 3."""
    wide = TEXT.replace('LEFT="0" NAME="In0"', 'LEFT="2" NAME="In0"')
    assert wide != TEXT
    pins = hwh.interrupt_pins(ElementTree.fromstring(wide.encode()))
    assert pins["btns_gpio/ip2intc_irpt"] == ("axi_intc_0", 3)
