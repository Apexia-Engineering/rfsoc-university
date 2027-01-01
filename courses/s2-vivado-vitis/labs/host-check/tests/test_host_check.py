# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests for host_check.py on machines that are written down here, so they run anywhere."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import host_check as hc  # noqa: E402


def ubuntu(version: str) -> dict[str, str]:
    base = ".".join(version.split(".")[:2])
    return hc.parse_os_release(f'NAME="Ubuntu"\nID=ubuntu\nVERSION_ID="{base}"\nVERSION="{version} LTS (Test)"\n')


@pytest.mark.parametrize(
    ("osr", "release", "verdict"),
    [
        (ubuntu("24.04.3"), "2026.1", hc.OK),
        (ubuntu("24.04"), "2026.1", hc.OK),
        (ubuntu("24.04.4"), "2026.1", hc.CHECK),  # newer than AMD tested for this release
        (ubuntu("24.04.4"), "2026.2", hc.OK),
        (ubuntu("20.04.6"), "2026.1", hc.FAIL),
        (ubuntu("26.04"), "2026.1", hc.FAIL),
        (ubuntu("26.04"), "2026.2", hc.OK),
        ({"ID": "rocky", "VERSION_ID": "9.6", "VERSION": "9.6 (Blue Onyx)"}, "2026.1", hc.OK),
        ({"ID": "rocky", "VERSION_ID": "9.4", "VERSION": "9.4 (Blue Onyx)"}, "2026.1", hc.CHECK),
        ({"ID": "rhel", "VERSION_ID": "7.9"}, "2026.1", hc.FAIL),
        ({"ID": "debian", "VERSION_ID": "13"}, "2026.1", hc.CHECK),
    ],
)
def test_os(osr, release, verdict):
    assert hc.check_os(osr, release)[1] == verdict


@pytest.mark.parametrize(("gb", "verdict"), [(8, hc.CHECK), (16, hc.CHECK), (24, hc.CHECK), (32, hc.OK), (64, hc.OK)])
def test_ram(gb, verdict):
    assert hc.check_ram(gb)[1] == verdict


@pytest.mark.parametrize(("free", "need", "verdict"), [(150, 200, hc.FAIL), (210, 200, hc.CHECK), (400, 200, hc.OK)])
def test_disk(free, need, verdict):
    assert hc.check_disk(free, need)[1] == verdict


def test_path_with_a_space_fails():
    assert hc.check_dest("/home/me/AMD Tools")[1] == hc.FAIL
    assert hc.check_dest("/tools/Xilinx")[1] == hc.OK


def test_arm_host_fails():
    assert hc.check_arch("aarch64")[1] == hc.FAIL


def test_tinfo_is_not_fooled_by_version_6():
    only6 = "\tlibtinfo.so.6 (libc6,x86-64) => /lib/x86_64-linux-gnu/libtinfo.so.6\n"
    assert hc.check_tinfo(only6, is_ubuntu=True)[1] == hc.FAIL
    assert hc.check_tinfo(only6 + only6.replace("so.6", "so.5"), is_ubuntu=True)[1] == hc.OK


def test_exit_code_follows_the_worst_line(capsys):
    assert hc.report([("a", hc.OK, ""), ("b", hc.CHECK, "")]) == 0
    assert hc.report([("a", hc.OK, ""), ("b", hc.FAIL, "")]) == 1
    assert "1 to fix, 0 to think about" in capsys.readouterr().out


@pytest.mark.parametrize(("gb", "verdict"), [(16.6, hc.CHECK), (17.5, hc.CHECK), (33.0, hc.OK)])
def test_memory_advice_follows_amds_numbers(gb, verdict):
    """Under the 17 GB peak it must say that a full design swaps. From there to 32 GB only Vitis is short."""
    _, got, text = hc.check_ram(gb)
    assert got == verdict
    assert ("swap" in text) == (gb < 17), text
