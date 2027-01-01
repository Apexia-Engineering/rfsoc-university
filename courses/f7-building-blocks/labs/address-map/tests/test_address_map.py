# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 9: the address-map checker on a real map and on a broken one."""
from __future__ import annotations

import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import address_map as am  # noqa: E402

REAL = am.load(LAB / "maps/rfsoc4x2_base.csv")


def test_the_base_overlay_map_is_clean() -> None:
    assert len(REAL) == 28
    assert am.check(REAL) == []


def test_decode() -> None:
    s = am.decode(REAL, 0xB003_0034)
    assert s and s.name == "radio/receiver/channel_01/axi_dma_imag"
    assert 0xB003_0034 - s.base == 0x34
    assert am.decode(REAL, 0xB013_0000) is None  # a hole inside a window
    assert am.window(0xB013_0000)[0] == "M_AXI_HPM1_FPD"
    assert am.window(0x1000) is None  # DDR, not the PL


def test_the_broken_map() -> None:
    problems = am.check(am.load(LAB / "maps/broken.csv"))
    assert len(problems) == 3
    assert any("overlap" in p for p in problems)
    assert any("not a multiple" in p for p in problems)
    assert any("not inside" in p for p in problems)


def test_size_must_be_a_power_of_two() -> None:
    assert am.check([am.Segment("odd", 0xA000_0000, 0x3000)]) != []


def test_reads_block_design_tcl(tmp_path) -> None:
    f = tmp_path / "bd.tcl"
    f.write_text(
        "  assign_bd_address -offset 0xA0000000 -range 0x00010000 -target_address_space "
        "[get_bd_addr_spaces zynq_ultra_ps_e_0/Data] [get_bd_addr_segs axi_dma_0/S_AXI_LITE/Reg] -force\n"
        "  assign_bd_address -offset 0x00000000 -range 0x80000000 -target_address_space "
        "[get_bd_addr_spaces axi_dma_0/Data_S2MM] [get_bd_addr_segs zynq_ultra_ps_e_0/SAXIGP2/HP0_DDR_LOW] -force\n"
    )
    assert am.load(f) == [am.Segment("axi_dma_0", 0xA000_0000, 0x1_0000)]
