# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The parser and the checker, on the compiled starter and solution."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import dt_check  # noqa: E402
import fdt  # noqa: E402

SOLUTION = (LAB / "fixtures/solution.dtb").read_bytes()
STARTER = (LAB / "fixtures/starter.dtb").read_bytes()


def test_solution_passes():
    assert dt_check.check(fdt.parse(SOLUTION)) == []


def test_starter_has_all_four_faults():
    said = " ".join(dt_check.check(fdt.parse(STARTER)))
    for word in ("8 GB", "last console= is tty0", "PHY address 12", "reg has 2 cells"):
        assert word in said, word


def test_later_overrides_win():
    root = fdt.parse(SOLUTION)
    assert root.find("/memory@800000000").cells("reg") == [0x8, 0, 0, 0x80000000]


@pytest.mark.parametrize("blob,why", [(b"", "short"), (b"\0" * 64, "not a device tree"), (SOLUTION[:-10], "cut short")])
def test_damaged_files_are_refused(blob, why):
    with pytest.raises(ValueError, match=why):
        fdt.parse(blob)
