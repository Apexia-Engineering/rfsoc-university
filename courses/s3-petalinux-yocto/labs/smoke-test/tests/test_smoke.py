# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""smoke.sh on made-up boards: a folder that looks like /proc and /sys."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "smoke.sh"


def board(tmp_path, mem_kb=4_014_000, cpus=4, root="/dev/mmcblk0p2 / ext4 rw 0 0", state="operating",
          carrier="1", net="eth0"):
    files = {
        "proc/device-tree/model": "S3 test board\0",
        "proc/version": "Linux version 6.12.40 (test)\n",
        "proc/cpuinfo": "".join(f"processor\t: {i}\n" for i in range(cpus)),
        "proc/meminfo": f"MemTotal:        {mem_kb} kB\nMemFree: 1 kB\n",
        "proc/mounts": f"rootfs / rootfs rw 0 0\n{root}\nproc /proc proc rw 0 0\n",
        "proc/uptime": "61.25 200.00\n",
        "sys/class/fpga_manager/fpga0/state": f"{state}\n",
        "sys/class/net/lo/carrier": "1\n",
    }
    if net:
        files[f"sys/class/net/{net}/carrier"] = f"{carrier}\n"
        files[f"sys/class/net/{net}/speed"] = "1000\n"
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return subprocess.run(["sh", str(SCRIPT)], capture_output=True, text=True, env={**os.environ, "R": str(tmp_path)})


def test_healthy_board_passes(tmp_path):
    r = board(tmp_path)
    assert r.returncode == 0 and r.stdout.strip().endswith("PASS"), r.stdout + r.stderr
    assert "BAD" not in r.stdout and "NOTE" not in r.stdout


@pytest.mark.parametrize("change,says", [
    ({"mem_kb": 8_100_000}, "more than the board has"),
    ({"mem_kb": 2_018_876}, "a bank is missing"),
    ({"cpus": 1}, "a core did not start"),
    ({"net": ""}, "no Ethernet port"),
])
def test_wrong_boards_fail(tmp_path, change, says):
    r = board(tmp_path, **change)
    assert r.returncode == 1 and says in r.stdout


@pytest.mark.parametrize("change,says", [
    ({"state": "unknown"}, "no bitstream loaded yet"),
    ({"carrier": "0"}, "has no link"),
    ({"root": "none / tmpfs rw 0 0"}, "changes vanish"),
])
def test_things_worth_knowing_do_not_fail(tmp_path, change, says):
    r = board(tmp_path, **change)
    assert r.returncode == 0 and says in r.stdout


def test_nfs_root_is_recognised(tmp_path):
    assert "over the network" in board(tmp_path, root="192.168.1.10:/srv/nfs/rfsoc / nfs rw 0 0").stdout
