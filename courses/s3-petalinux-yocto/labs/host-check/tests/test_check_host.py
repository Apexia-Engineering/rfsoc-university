# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The rules in check_host.py, on made-up hosts, plus one run on the machine the test runs on."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_host as ch  # noqa: E402

GOOD = ch.Host()


def level(name, flow="petalinux", **changes):
    found = ch.judge(dataclasses.replace(GOOD, **changes), ch.FLOWS[flow])
    hit = [f.level for f in found if f.name == name]
    return hit[0] if hit else None


@pytest.mark.parametrize("flow", ch.FLOWS)
def test_a_good_host_has_nothing_to_fix(flow):
    assert {f.level for f in ch.judge(GOOD, ch.FLOWS[flow])} == {"OK"}


@pytest.mark.parametrize("disk,flow,want", [
    (100, "petalinux", "OK"), (99, "petalinux", "CHECK"), (49, "petalinux", "STOP"),
    (100, "yocto-wrynose", "CHECK"), (140, "yocto-wrynose", "OK"),
])
def test_disk(disk, flow, want):
    assert level("free disk", flow, disk_gb=disk) == want


def test_memory_minimum_depends_on_the_release():
    assert level("memory", "yocto-scarthgap", ram_gb=7.7, cores=4) == "OK"     # sold as 8 GB
    assert level("memory", "yocto-wrynose", ram_gb=15.5) == "STOP"
    assert level("memory", "yocto-wrynose", ram_gb=31.2) == "OK"


def test_many_cores_and_little_memory_is_flagged():
    assert level("memory per core", ram_gb=16, cores=32) == "CHECK"
    assert level("memory per core", ram_gb=32, cores=16) is None


@pytest.mark.parametrize("change", [
    {"uid": 0}, {"machine": "aarch64"}, {"fs_type": "nfs"}, {"fs_type": "v9fs"},
    {"fs_case_sensitive": False}, {"utf8_locale": False}, {"python": (3, 6)}, {"gcc": 7},
    {"missing": ("chrpath",)},
])
def test_things_that_stop_a_build(change):
    found = ch.judge(dataclasses.replace(GOOD, **change), ch.FLOWS["petalinux"])
    assert any(f.level == "STOP" for f in found)
    assert all(f.says for f in found if f.level != "OK"), "every problem says what to do"


@pytest.mark.parametrize("os_id,version,want", [
    ("ubuntu", "24.04.3", "OK"), ("ubuntu", "22.04.5", "OK"), ("rocky", "9.6", "OK"),
    ("ubuntu", "24.04.5", "CHECK"), ("ubuntu", "24.04", "CHECK"), ("debian", "12", "CHECK"),
])
def test_petalinux_lists_point_releases(os_id, version, want):
    assert level("system", os_id=os_id, os_version=version) == want


def test_the_point_release_is_read_from_this_machine():
    """VERSION_ID alone says 24.04 on every 24.04.x, which would hide the point release."""
    h = ch.probe(".")
    assert h.os_version[:1].isdigit() and h.os_version in Path("/etc/os-release").read_text()


def test_dash_matters_to_petalinux_only():
    assert level("/bin/sh", sh="/usr/bin/dash") == "CHECK"
    assert level("/bin/sh", "yocto-scarthgap", sh="/usr/bin/dash") == "OK"


def test_gcc_9_is_enough_for_scarthgap_and_not_for_wrynose():
    assert level("gcc", "yocto-scarthgap", gcc=9) == "OK"
    assert level("gcc", "yocto-wrynose", gcc=9) == "STOP"


def test_missing_tools_name_the_package():
    found = ch.judge(dataclasses.replace(GOOD, missing=("makeinfo", "xz")), ch.FLOWS["petalinux"])
    says = next(f.says for f in found if f.name == "host tools")
    assert says == "sudo apt install texinfo xz-utils"


def test_it_runs_on_this_machine(tmp_path, capsys):
    rc = ch.report(ch.probe(str(tmp_path)), "petalinux")
    out = capsys.readouterr().out
    assert rc in (0, 1) and out.splitlines()[-1].startswith(("READY", "NOT READY"))
