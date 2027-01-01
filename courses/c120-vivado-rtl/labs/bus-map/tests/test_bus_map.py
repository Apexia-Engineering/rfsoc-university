# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""bus_map.py against the real base overlay map, and against maps that are broken on purpose."""
from __future__ import annotations

import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import bus_map as bm  # noqa: E402

BASE = bm.load(LAB / "maps/base_overlay.csv")
PS = "zynq_ultra_ps_e_0/Data"

TCL = """
  # Create address segments
  assign_bd_address -offset 0xA0000000 -range 0x00010000 -target_address_space [get_bd_addr_spaces zynq_ultra_ps_e_0/Data] [get_bd_addr_segs regs_0/s_axil/reg0] -force
  assign_bd_address -offset 0x00000000 -range 0x80000000 -with_name SEG_ddr -target_address_space [get_bd_addr_spaces axi_dma_0/Data_S2MM] [get_bd_addr_segs zynq_ultra_ps_e_0/SAXIGP2/HP0_DDR_LOW]
"""


def seg(base, size, name="x", space="m"):
    return bm.Segment(space, name, base, size)


def test_base_overlay_is_legal():
    assert bm.problems(BASE) == []
    assert len(bm.spaces(BASE)) == 12


def test_rfdc_registers():
    (hit,) = bm.find(BASE, 0xB00C0008)
    assert hit.name == "radio/rfdc/s_axi/Reg" and hit.size == 256 * bm.KB
    assert hit.base % hit.size == 0


def test_ethernet_dma_sees_half_the_memory():
    low_only = [w.split(":")[0] for w in bm.warnings(BASE)]
    assert low_only == ["address_remap_0/M_AXI_out", "CMAC/axi_dma/Data_MM2S", "CMAC/axi_dma/Data_S2MM"]
    assert bm.buffer_ok(BASE, "CMAC/axi_dma/Data_S2MM", 0x7000_0000, 1 << 20)
    assert not bm.buffer_ok(BASE, "CMAC/axi_dma/Data_S2MM", 0x8_7000_0000, 1 << 20)
    assert not bm.buffer_ok(BASE, "CMAC/axi_dma/Data_S2MM", 0x7FFF_0000, 1 << 20)     # runs off the end
    assert bm.buffer_ok(BASE, "radio/receiver/channel_00/axi_dma_real/Data_S2MM", 0x8_7000_0000, 1 << 20)


def test_reads_tcl():
    segs = bm.read_tcl(TCL)
    assert [(s.space, s.base, s.size) for s in segs] == [
        (PS, 0xA0000000, 0x10000), ("axi_dma_0/Data_S2MM", 0, 0x80000000)]


def test_broken_maps_are_caught():
    assert "overlaps" in bm.problems([seg(0xA0000000, 0x10000), seg(0xA0008000, 0x8000)])[0]
    assert "multiple" in bm.problems([seg(0xA0010000, 0x40000)])[0]
    assert "power of two" in bm.problems([seg(0xA0000000, 0x3000)])[0]
    assert "power of two" in bm.problems([seg(0xA0000000, 0x400)])[0]
    # the same address in two masters' maps is not an overlap
    assert bm.problems([seg(0, 0x1000, space="a"), seg(0, 0x1000, space="b")]) == []


def test_place():
    at = bm.place([64 * bm.KB, 4 * bm.KB, 256 * bm.KB, 64 * bm.KB], 0xA0000000)
    assert at == [0xA0000000, 0xA0010000, 0xA0040000, 0xA0080000]
    assert bm.problems([seg(b, s) for b, s in zip(at, [0x10000, 0x1000, 0x40000, 0x10000])]) == []
