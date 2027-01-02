# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests for license_check.py on invented license files."""
import datetime as dt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import license_check as lc  # noqa: E402

BUILD_PC = {"3cecef123456"}
TODAY = dt.date(2026, 12, 31)


def read(name: str) -> lc.LicenseFile:
    return lc.parse((HERE / name).read_text(encoding="utf-8"))


def test_reads_continued_lines():
    lic = read("node_locked.lic.txt")
    assert [ln.name for ln in lic.lines] == ["EXAMPLE_TOOL", "EXAMPLE_IP"]
    assert lic.lines[0].hosts == ["3cecef123456"]
    assert lic.lines[0].expires == dt.date(2027, 11, 12)
    assert lic.lines[1].expires is None
    assert lic.servers == []


def test_good_on_its_own_machine():
    text, bad = lc.judge(read("node_locked.lic.txt"), BUILD_PC, TODAY)
    assert bad == 0
    assert text[0].startswith("node-locked")
    assert "316 days" in text[1]


def test_wrong_machine_is_a_problem():
    text, bad = lc.judge(read("node_locked.lic.txt"), {"3cecef999999"}, TODAY)
    assert bad == 2 and "no interface here has that address" in "\n".join(text)


def test_expired_is_a_problem():
    _, bad = lc.judge(read("node_locked.lic.txt"), BUILD_PC, dt.date(2027, 11, 13))
    assert bad == 1  # the permanent line is still good


def test_floating_file_is_recognised():
    text, bad = lc.judge(read("floating.lic.txt"), BUILD_PC, TODAY)
    assert bad == 0
    assert "floating license: run it on server lic-server" in text[0] and "port 2100" in text[0]


def test_container_address_is_called_out():
    text, bad = lc.judge(read("container.lic.txt"), {"0242ac110002"}, TODAY)
    assert bad == 1 and "made by software" in "\n".join(text)


def test_locally_administered_bit():
    for mac in ("0242ac110002", "a6123456789a", "fe0000000001"):
        assert lc.mac_notes(mac)
    for mac in ("3cecef123456", "00e04c680001"):
        assert not lc.mac_notes(mac)


def test_empty_file_is_a_problem():
    assert lc.judge(lc.parse("# nothing\n"), BUILD_PC, TODAY)[1] == 1


def test_virtual_machine_addresses_look_real_and_are_not():
    for mac, maker in (("000c29aabbcc", "VMware"), ("080027123456", "VirtualBox"), ("00155d010203", "Hyper-V")):
        assert maker in lc.mac_notes(mac)
    text, bad = lc.judge(lc.parse("INCREMENT A xilinxd 2027.11 12-nov-2027 uncounted HOSTID=080027123456"),
                         {"080027123456"}, TODAY)
    assert bad == 1 and "VirtualBox" in "\n".join(text)
