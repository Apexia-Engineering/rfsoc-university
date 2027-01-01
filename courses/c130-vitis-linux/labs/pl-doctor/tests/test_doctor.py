# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Healthy boards, boards with one thing wrong, and one with three. The files look like those of a real kernel: the lines of
/proc/interrupts and the names under /sys are copied from labs/uio/qemu."""
from __future__ import annotations

import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("SRC", "solution"))]
from board import Board, Want  # noqa: E402
from doctor import diagnose  # noqa: E402

UIO = "uio_pdrv_genirq"
WANT = Want(0xA0000000, 0x10000, 89, UIO)


def build(root: Path, state="operating", node=True, status=None, compatible="generic-uio", device=True, driver=UIO,
          loaded=True, size=0x10000, gic=121, count=40, deferred=None) -> Board:
    """A root folder with the files that the doctor reads."""
    def put(path: str, data: str | bytes) -> None:
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data.encode() if isinstance(data, str) else data)
    if state:
        put("sys/class/fpga_manager/fpga0/state", state + "\n")
    (root / "proc/device-tree").mkdir(parents=True)
    if node:
        n = "proc/device-tree/pl-bus/spectrum@a0000000/"
        put(n + "compatible", compatible + "\0")
        put(n + "reg", struct.pack(">4I", 0, 0xA0000000, 0, size))
        if status:
            put(n + "status", status + "\0")
    d = root / "sys/bus/platform"
    (d / "devices").mkdir(parents=True)
    (d / "drivers").mkdir()
    if loaded:
        (d / "drivers" / UIO).mkdir()
    if device:
        here = d / "devices/a0000000.spectrum"
        here.mkdir()
        if driver:
            (d / "drivers" / driver).mkdir(exist_ok=True)
            (here / "driver").symlink_to(d / "drivers" / driver)
            put("sys/bus/platform/devices/a0000000.spectrum/uio/uio0/maps/map0/size", f"0x{size:016x}\n")
    if deferred:
        put("sys/kernel/debug/devices_deferred", f"a0000000.spectrum\t{deferred}\n")
    lines = ["           CPU0       CPU1       ", " 12:       2360       2041 GIC-0  27 Level     arch_timer"]
    if gic and driver and device:
        lines.append(f" 20:  {count:9d}          0 GIC-0 {gic:3d} Level     spectrum@a0000000")
    put("proc/interrupts", "\n".join(lines) + "\n")
    return Board(root)


@pytest.mark.parametrize("fault, layer, word", [
    (dict(), "ok", ""),
    (dict(state="unknown"), "pl", "bitstream"),
    (dict(node=False, device=False), "node", "a0000000"),
    (dict(status="disabled", device=False), "status", "disabled"),
    (dict(device=False), "device", ""),
    (dict(driver=None, loaded=False), "driver", UIO),
    (dict(driver=None, compatible="generic-uoi"), "driver", "generic-uoi"),
    (dict(driver=None, deferred="platform: supplier clk not ready"), "deferred", "supplier clk"),
    (dict(size=0x1000), "window", "0x1000"),
    (dict(gic=None), "interrupt", ""),
    (dict(gic=153), "interrupt", "153"),
    (dict(gic=122), "interrupt", "122"),
])
def test_one_fault(tmp_path, fault, layer, word):
    got, text = diagnose(build(tmp_path, **fault), WANT)
    assert got == layer, text
    assert word in text


def test_the_first_broken_layer_wins(tmp_path):
    """No bitstream, and a wrong number too. The number is not what to repair first."""
    assert diagnose(build(tmp_path, state="unknown", gic=153, size=0x1000), WANT)[0] == "pl"


@pytest.mark.parametrize("before, after, layer", [(40, 40, "silent"), (40, 331, "ok"), (40, 2_400_000, "storm")])
def test_two_looks_at_the_counter(tmp_path, before, after, layer):
    first, later = build(tmp_path / "1", count=before), build(tmp_path / "2", count=after)
    assert diagnose(first, WANT, later)[0] == layer


def test_the_program_on_saved_files(tmp_path):
    build(tmp_path, gic=153)
    r = subprocess.run([sys.executable, str(LAB / "pl_doctor.py"), "0xA0000000", "0x10000", "pl_ps_irq0[0]", UIO,
                        "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.startswith("interrupt: listens to GIC 153"), r.stdout + r.stderr
