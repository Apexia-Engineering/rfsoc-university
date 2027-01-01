# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""xsa_check.py on small archives made here. Real exports are megabytes, and not ours to hand out."""
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import xsa_check  # noqa: E402

GOOD = {"UART0__PERIPHERAL__ENABLE": "0", "UART1__PERIPHERAL__ENABLE": "1", "UART1__PERIPHERAL__IO": "MIO 32 .. 33",
        "CRF_APB__ACPU_CTRL__FREQMHZ": "1200", "CRF_APB__ACPU_CTRL__ACT_FREQMHZ": "1199.999756",
        "CRL_APB__UART0_REF_CTRL__FREQMHZ": "100", "CRL_APB__UART0_REF_CTRL__ACT_FREQMHZ": "25",
        "TTC0__PERIPHERAL__ENABLE": "1", "USE__IRQ0": "1"}


def make(tmp_path, settings=None, files=("design.bit", "psu_init.c"), ranges=(("gpio", 0xA0000000, 0xA000FFFF),)):
    params = "".join(f'<PARAMETER NAME="PSU__{k}" VALUE="{v}"/>' for k, v in {**GOOD, **(settings or {})}.items())
    maps = "".join(f'<MEMRANGE INSTANCE="{n}" BASEVALUE="0x{a:X}" HIGHVALUE="0x{b:X}"/>' for n, a, b in ranges)
    path = tmp_path / "design.xsa"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("design.hwh", f'<EDKSYSTEM><MODULES><MODULE MODTYPE="zynq_ultra_ps_e">{params}{maps}</MODULE></MODULES></EDKSYSTEM>')
        for f in files:
            z.writestr(f, "x")
    return path


def words(tmp_path, **kw):
    return xsa_check.describe(xsa_check.read(make(tmp_path, **kw)))


def test_a_good_design_has_nothing_to_stop_for(tmp_path):
    text = words(tmp_path)
    assert not any(line.startswith("STOP") for line in text)
    assert "psu_uart_1" in " ".join(text) and any("0x00A0000000      64 KiB  gpio" in line for line in text)


def test_a_clock_that_came_out_wrong_is_named_with_its_factor(tmp_path):
    text = words(tmp_path, settings={"CRL_APB__TIMESTAMP_REF_CTRL__FREQMHZ": "100", "CRL_APB__TIMESTAMP_REF_CTRL__ACT_FREQMHZ": "33.333328"})
    assert [t for t in text if "timer: asked" in t] == ["look   processor's timer: asked for 100 MHz, got 33.3333 MHz   x 0.333"]


def test_the_clock_of_a_uart_that_is_off_does_not_matter(tmp_path):
    assert not any("UART0" in line for line in words(tmp_path))


@pytest.mark.parametrize("change,says", [
    ({"files": ("psu_init.c",)}, "no bitstream"),
    ({"files": ("design.bit",)}, "no psu_init"),
    ({"settings": {"UART1__PERIPHERAL__ENABLE": "0"}}, "no UART"),
    ({"settings": {"TTC0__PERIPHERAL__ENABLE": "0"}}, "no triple timer"),
    ({"settings": {"USE__IRQ0": "0"}}, "no interrupt from the PL"),
    ({"ranges": ()}, "nothing in the PL"),
])
def test_what_is_missing_is_said(tmp_path, change, says):
    assert any(says in line for line in words(tmp_path, **change))


def test_an_archive_without_a_block_design(tmp_path):
    path = tmp_path / "x.xsa"
    zipfile.ZipFile(path, "w").close()
    with pytest.raises(SystemExit, match="no .hwh"):
        xsa_check.read(path)
