# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The archive, read back by hand and by cpio, and the device tree fix on a tiny tree."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import fdt  # noqa: E402
import mkinitramfs as mk  # noqa: E402

INIT = (LAB / "rootfs/init").read_bytes()
ARCHIVE = mk.newc(mk.tree(INIT, b"\x7fELF pretend busybox"))


def read_newc(b):
    at, out = 0, {}
    while True:
        assert b[at:at + 6] == b"070701", f"bad magic at {at}"
        f = [int(b[at + 6 + 8 * i:at + 14 + 8 * i], 16) for i in range(13)]
        mode, size, major, minor, namesize = f[1], f[6], f[9], f[10], f[11]
        name = b[at + 110:at + 110 + namesize - 1].decode()
        data_at = (at + 110 + namesize + 3) & ~3
        if name == "TRAILER!!!":
            return out
        out[name] = (mode, b[data_at:data_at + size], (major, minor))
        at = (data_at + size + 3) & ~3


def test_init_is_there_and_runnable():
    mode, data, _ = read_newc(ARCHIVE)["init"]
    assert data == INIT and mode & 0o111 and data.startswith(b"#!/bin/busybox sh\n")


def test_console_is_a_device_not_a_file():
    mode, _, dev = read_newc(ARCHIVE)["dev/console"]
    assert mode & 0o170000 == mk.CHAR and dev == (5, 1)


def test_directories_come_before_their_contents():
    names = list(read_newc(ARCHIVE))
    for n in names:
        if "/" in n:
            assert names.index(n.rsplit("/", 1)[0]) < names.index(n)


@pytest.mark.skipif(not shutil.which("cpio"), reason="cpio is not installed")
def test_cpio_agrees():
    out = subprocess.run(["cpio", "-t", "--quiet"], input=ARCHIVE, capture_output=True, check=True)
    assert out.stdout.decode().split() == list(read_newc(ARCHIVE))


TINY = """/dts-v1/;
/ { fw: fw { #clock-cells = <1>; #reset-cells = <1>; #power-domain-cells = <1>; pins: pins { }; };
  axi { #address-cells = <2>; #size-cells = <2>;
    serial@ff000000 { reg = <0 0xff000000 0 0x1000>; clocks = <&fw 56>, <&fw 31>; assigned-clocks = <&fw 56>;
      resets = <&fw 34>; power-domains = <&fw 33>; pinctrl-names = "default"; pinctrl-0 = <&pins>; }; }; };
"""


def uart_after(fix: Path):
    dts = TINY + fix.read_text()
    out = subprocess.run(["dtc", "-q", "-I", "dts", "-O", "dtb"], input=dts.encode(), capture_output=True, check=True)
    root = fdt.parse(out.stdout)
    return root, root.find("/axi/serial@ff000000")


@pytest.mark.skipif(not shutil.which("dtc"), reason="dtc is not installed")
def test_the_solution_frees_the_uart_from_the_firmware():
    root, uart = uart_after(LAB / "solution/uart-fix.dtsi")
    for gone in ("power-domains", "resets", "assigned-clocks", "pinctrl-0"):
        assert gone not in uart.props
    clocks = [fdt.by_phandle(root, h) for h in uart.cells("clocks")]
    assert len(clocks) == 2 and all(c.text("compatible") == "fixed-clock" for c in clocks)
    assert clocks[0].cells("clock-frequency") == [100_000_000]


@pytest.mark.skipif(not shutil.which("dtc"), reason="dtc is not installed")
def test_the_starter_still_waits_for_the_firmware():
    _, uart = uart_after(LAB / "uart-fix.dtsi")
    assert "power-domains" in uart.props
