# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The .xsa reader, on a small archive made here with the same file layout as Vivado's."""
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import xsa_info as xi  # noqa: E402

HWH = """<EDKSYSTEM TIMESTAMP="Thu Jan 14 09:30:00 2027" VIVADOVERSION="2026.1">
<SYSTEMINFO DEVICE="xczu48dr" PACKAGE="ffvg1517" SPEEDGRADE="-2" NAME="rf"/>
<MODULES>
<MODULE FULLNAME="/rf_ctrl" INSTANCE="rf_ctrl" MODTYPE="rf_ctrl" VLNV="xilinx.com:module_ref:rf_ctrl:1.0"/>
<MODULE FULLNAME="/ps" INSTANCE="ps" MODTYPE="zynq_ultra_ps_e" VLNV="xilinx.com:ip:zynq_ultra_ps_e:3.5"><MEMORYMAP>
<MEMRANGE BASEVALUE="0xA0010000" HIGHVALUE="0xA001FFFF" INSTANCE="rf_ctrl"/>
<MEMRANGE BASEVALUE="0xA0000000" HIGHVALUE="0xA000FFFF" INSTANCE="build_info"/>
</MEMORYMAP></MODULE></MODULES></EDKSYSTEM>"""
XML = '<Root><GenAppInfo Name="Vivado" Version="2026.1" TimeStamp="Thu Jan 14 09:45:00 2027"/><DSA Fixed="true"/></Root>'


def bit(part="xczu48dr-ffvg1517-2-e"):
    def item(key, text):
        raw = text.encode() + b"\0"
        return key + len(raw).to_bytes(2, "big") + raw
    return (b"\0\x09" + bytes(9) + b"\0\x01" + item(b"a", "rf_wrapper;UserID=0XFFFFFFFF") + item(b"b", part)
            + item(b"c", "2027/01/14") + item(b"d", "09:44:10") + b"e\0\0\0\0")


def make(path, **parts):
    files = {"xsa.xml": XML, "rf.hwh": HWH, "rf_wrapper.bit": bit(), "psu_init.tcl": "#"} | parts
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            if data is not None:
                z.writestr(name.replace("_dot_", "."), data)
    return path


def test_reads_everything(tmp_path):
    x = xi.read(make(tmp_path / "rf.xsa"))
    assert (x.vivado, x.fixed, x.part) == ("2026.1", True, "xczu48dr-ffvg1517-2")
    assert x.bit_header["part"] == "xczu48dr-ffvg1517-2-e" and x.bit_header["time"] == "09:44:10"
    assert x.map == [(0xA0000000, 0xA000FFFF, "build_info"), (0xA0010000, 0xA001FFFF, "rf_ctrl")]
    assert not x.warnings


@pytest.mark.parametrize("change,word", [
    ({"rf_wrapper.bit": None}, "no bitstream"),
    ({"rf.hwh": None}, "no .hwh"),
    ({"rf_wrapper.bit": bit("xczu28dr-ffvg1517-2-e")}, "xczu28dr"),
])
def test_warns(tmp_path, change, word):
    x = xi.read(make(tmp_path / "rf.xsa", **change))
    assert len(x.warnings) == 1 and word in x.warnings[0]
    assert xi.main([str(tmp_path / "rf.xsa")]) == 1


def test_pynq_names_match(tmp_path):
    made = xi.for_pynq(make(tmp_path / "rf.xsa"), tmp_path / "out")
    assert [p.name for p in made] == ["rf.bit", "rf.hwh"]
    assert made[1].read_text() == HWH


def test_stamp():
    assert xi.stamp(0x70B69A5E) == datetime(2027, 1, 14, 9, 41, 30)
