# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Dry runs of build.tcl and program.tcl against a pretend Vivado (vivado_stub.tcl).

A build script is a program, so it deserves tests. Above all, test that it FAILS when it should.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent.parent / "blinky-vivado"
TCLSH = shutil.which("tclsh") or shutil.which("tclsh8.6")
pytestmark = pytest.mark.skipif(TCLSH is None, reason="needs tclsh (Ubuntu package tcl)")


def tcl(cwd: Path, script: str, *args: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [TCLSH, str(TESTS / "vivado_stub.tcl"), str(SCRIPTS / script), *args],
        cwd=cwd, env={**os.environ, **env}, capture_output=True, text=True, check=False,
    )


def test_good_build_writes_a_stamped_bitstream(tmp_path):
    r = tcl(tmp_path, "build.tcl")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "blinky: PASS" in r.stdout
    assert "synth_design -top blinky_4x2 -part xczu48dr-ffvg1517-2-e" in r.stdout
    stamp = (tmp_path / "blinky_4x2.userid").read_text().strip()
    assert len(stamp) == 8 and int(stamp, 16) >= 0
    assert f"BITSTREAM.CONFIG.USERID 0x{stamp}" in r.stdout


def test_a_build_with_uncommitted_edits_is_not_named_after_the_commit(tmp_path):
    """Two different builds must not carry the same number, so the lab is copied into its own repository."""
    lab = tmp_path / "labs"
    shutil.copytree(SCRIPTS, lab / "blinky-vivado", ignore=shutil.ignore_patterns("build*", ".Xil"))
    shutil.copy(SCRIPTS / "build.tcl", lab / "blinky-vivado" / "build.tcl")
    shutil.copytree(TESTS.parent / "rtl", lab / "blinky" / "rtl")
    git = ["git", "-C", str(lab), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "first"]):
        subprocess.run([*git, *args], check=True, capture_output=True)
    head = subprocess.run([*git, "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()

    def stamp() -> str:
        work = tmp_path / "work"
        work.mkdir(exist_ok=True)
        r = subprocess.run([TCLSH, str(TESTS / "vivado_stub.tcl"), str(lab / "blinky-vivado" / "build.tcl")],
                           cwd=work, capture_output=True, text=True, check=False)
        assert r.returncode == 0, r.stdout + r.stderr
        return (work / "blinky_4x2.userid").read_text().strip()

    assert stamp() == head
    rtl = lab / "blinky" / "rtl" / "blinky.vhd"
    rtl.write_text(rtl.read_text() + "-- edited\n")
    assert stamp() != head


def test_both_languages_read_the_right_files(tmp_path):
    for hdl, ext in (("vhdl", "vhd"), ("sv", "sv")):
        out = tcl(tmp_path, "build.tcl", HDL=hdl).stdout
        for name in ("blinky", "blinky_4x2"):
            assert f"rtl/{name}.{ext}" in out


def test_free_tier_build_stops_before_the_bitstream(tmp_path):
    r = tcl(tmp_path, "build.tcl", BOARD="any")
    assert r.returncode == 0 and "xczu1cg-sbva484-1-e" in r.stdout
    assert "write_bitstream" not in r.stdout


@pytest.mark.parametrize(
    ("env", "reason"),
    [
        ({"STUB_PARTS": ""}, "does not know"),
        ({"STUB_REGS": "0"}, "removed every register"),
        ({"STUB_CLOCKS": ""}, "no clock is defined"),
        ({"STUB_PERIOD": "100.000", "STUB_WNS": "98.5"}, "the clock period is 100.000 ns"),
        ({"STUB_WNS": "inf"}, "not constrained"),
        ({"STUB_WNS": ""}, "not constrained"),
        ({"STUB_WNS": "-0.012"}, "timing is not met"),
        ({"STUB_WHS": "-0.001"}, "timing is not met"),
        ({"STUB_CRITICAL": "2"}, "critical warning"),
    ],
)
def test_bad_builds_stop_without_a_bitstream(tmp_path, env, reason):
    r = tcl(tmp_path, "build.tcl", **env)
    assert r.returncode == 1 and reason in r.stdout, r.stdout + r.stderr
    assert not (tmp_path / "blinky_4x2.bit").exists()


@pytest.fixture
def built(tmp_path):
    assert tcl(tmp_path, "build.tcl").returncode == 0
    return tmp_path, (tmp_path / "blinky_4x2.userid").read_text().strip()


def test_programs_the_right_device(built):
    folder, stamp = built
    r = tcl(folder, "program.tcl", "blinky_4x2.bit", STUB_USERCODE=f"0X{stamp.upper()}")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "program_hw_devices xczu48dr_0" in r.stdout and "PASS" in r.stdout


@pytest.mark.parametrize(
    ("env", "reason"),
    [
        ({"STUB_TARGETS": ""}, "no cable"),
        ({"STUB_TARGETS": "a b"}, "more than one cable"),
        ({"STUB_DEVICES": "xczu28dr_0 arm_dap_1"}, "no xczu48dr in the chain"),
        ({"STUB_DEVICES": "arm_dap_0"}, "no xczu48dr in the chain"),
        ({"STUB_DONE": "0"}, "did not finish configuring"),
        ({"STUB_USERCODE": "0xffffffff"}, "some other bitstream"),
    ],
)
def test_programming_stops_when_something_is_off(built, env, reason):
    r = tcl(built[0], "program.tcl", "blinky_4x2.bit", **env)
    assert r.returncode == 1 and reason in r.stdout, r.stdout + r.stderr


def test_missing_bitstream(tmp_path):
    r = tcl(tmp_path, "program.tcl", "nowhere.bit")
    assert r.returncode == 1 and "no bitstream" in r.stdout
