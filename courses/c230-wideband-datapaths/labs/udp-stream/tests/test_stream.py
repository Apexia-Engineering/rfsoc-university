# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230 module 6: the meter on hand-made sequences, then a real stream over the loopback interface."""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / os.environ.get("C230_SRC", "work")), str(LAB), str(LAB.parent)]
import framing  # noqa: E402
import sender  # noqa: E402
from lossmeter import LossMeter  # noqa: E402


@pytest.mark.parametrize("seen,lost,late,repeated", [
    ([0, 1, 2, 3, 4], 0, 0, 0),
    ([0, 1, 4, 5], 2, 0, 0),                      # 2 and 3 never came
    ([0, 2, 1, 3], 0, 1, 0),                      # 1 was late, not lost
    ([0, 1, 1, 2], 0, 0, 1),
    ([0, 5, 2, 3, 2, 6], 2, 2, 1),                # 1 and 4 lost; 2 and 3 late; 2 again
    ([7, 8, 10], 1, 0, 0),                        # joining a stream that is already running
])
def test_meter(seen, lost, late, repeated):
    m = LossMeter()
    kept = sum(m.add(s) for s in seen)
    assert (m.lost, m.late, m.repeated) == (lost, late, repeated)
    assert m.received == kept == len(set(seen))


def test_lost_at_the_end():
    m = LossMeter(0)
    for s in (0, 1, 2):
        m.add(s)
    m.finish(5)
    assert m.lost == 2


def test_header_is_one_beat():
    f = framing.frame(bytes(8192), 5, 5 * 2048, dst_mac=1, src_mac=2, dst_ip="10.0.0.1", src_ip="10.0.0.2", dst_port=3, src_port=4)
    assert len(f) == 64 + 8192 and framing.ip_checksum(f[14:34]) == 0
    assert framing.parse(f[42:]).timestamp == 10240


def test_loopback(tmp_path):
    """500 packets at a low rate, about 2 % held back and 2 % swapped. Everything must add up."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("", 0))
        port = s.getsockname()[1]
    total, size = 500, 1024
    rx = subprocess.Popen([sys.executable, str(LAB / "receiver.py"), "--port", str(port), "--total", str(total), "--bytes", str(size),
                           "--save", str(tmp_path / "x.npy")], stdout=subprocess.PIPE, text=True)
    assert "listening" in rx.stdout.readline()
    tx = subprocess.run([sys.executable, str(LAB / "sender.py"), "--port", str(port), "--packets", str(total), "--bytes", str(size),
                         "--mbps", "4", "--lose", "0.02", "--swap", "0.02"], capture_output=True, text=True, check=True).stdout
    text = rx.communicate(timeout=60)[0]
    held, swapped = map(int, re.search(r"(\d+) held back, (\d+) swapped", tx).groups())
    lost, late = map(int, re.search(r"lost (\d+) .*late (\d+)", text).groups())
    drops = re.search(r"dropped (\d+)", text)
    drops = int(drops.group(1)) if drops else lost - held     # only Linux reports them
    assert held > 0 and swapped > 0
    assert lost == held + drops, f"{held} held back and {drops} dropped by the kernel, but the receiver counts {lost}\n{text}"
    if not drops:
        assert late == swapped
    got = np.load(tmp_path / "x.npy").reshape(total, -1)
    want = np.frombuffer(sender.samples(0, total * size // 4), dtype="<i2").reshape(total, -1)
    here = got.any(axis=1)
    assert here.sum() == total - lost
    assert np.array_equal(got[here], want[here]), "a packet's samples landed in the wrong place"
