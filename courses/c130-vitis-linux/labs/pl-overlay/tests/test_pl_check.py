# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The checker finds each fault on its own, and nothing in a correct tree."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import pl_check  # noqa: E402

fdt = pl_check.fdt
DESIGN = json.loads((LAB / "design.json").read_text(encoding="utf-8"))


def merged(source: str, folder: Path) -> list[str]:
    (folder / "pl.dtso").write_text(source, encoding="utf-8")
    for args in (["dtc", "-q", "-@", "-I", "dts", "-O", "dtb", "-o", "base.dtb", str(LAB / "dts/base.dts")],
                 ["dtc", "-q", "-@", "-I", "dts", "-O", "dtb", "-o", "pl.dtbo", "pl.dtso"],
                 ["fdtoverlay", "-i", "base.dtb", "-o", "all.dtb", "pl.dtbo"]):
        subprocess.run(args, cwd=folder, check=True)
    return pl_check.check(fdt.parse((folder / "all.dtb").read_bytes()), DESIGN)


def test_the_compiled_solution_is_clean():
    assert pl_check.check(fdt.parse((LAB / "fixtures/solution.dtb").read_bytes()), DESIGN) == []


def test_the_compiled_starter_has_six_faults():
    bad = pl_check.check(fdt.parse((LAB / "fixtures/starter.dtb").read_bytes()), DESIGN)
    assert len(bad) == 6, bad


def test_interrupt_numbers():
    """Against PYNQ's own fragment, pynq_uio_zynqmp.dtsi: interrupts = <0x0 0x59 0x4> for input 0."""
    assert pl_check.spi("pl_ps_irq0[0]") == 0x59 == 89
    assert pl_check.spi("pl_ps_irq0[7]") == 96
    assert pl_check.spi("pl_ps_irq1[0]") == 104 and pl_check.spi("pl_ps_irq1[7]") == 111


@pytest.mark.skipif(shutil.which("dtc") is None, reason="needs dtc")
@pytest.mark.parametrize("old, new, says", [
    ('"generic-uio"', '"generic-uoi"', "no driver claims generic-uoi"),
    ("0xa0000000 0x0 0x10000>", "0xa0000000 0x0 0x1000>", "reg covers 0x1000"),
    ("0xa0010000 0x0 0x10000>", "0xa0010000 0x0 0x100000>", "more than the block's"),
    ("<0 89 4>", "<0 121 4>", "listens to ID 153"),
    ("<0 89 4>", "<0 90 4>", "interrupt 90, and pl_ps_irq0[0] is 89"),
    ("<0 89 4>", "<1 89 4>", "interrupt type 1"),
    ("<0 90 4>", "<0 90 1>", "asks for rising edge"),
    ("interrupts = <0 89 4>;", "", "no interrupts property"),
    ("#dma-cells = <1>;", '#dma-cells = <1>; status = "disabled";', 'status is "disabled"'),
    ("reg = <0x0 0xa0080000", "reg = <0x0 0xa0090000", "reg says 0xA0090000"),
    ("gpio@a0080000", "gpio@a0090000", None),       # the name alone is only a name
])
def test_one_fault_at_a_time(tmp_path, old, new, says):
    source = (LAB / "solution/pl.dtso").read_text(encoding="utf-8")
    assert source.count(old) == 1
    bad = merged(source.replace(old, new), tmp_path)
    if says is None:
        assert bad == []
    else:
        assert len(bad) == 1 and says in bad[0], bad
