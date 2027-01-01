# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""230: the numbers the lessons quote, worked out a second way."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fifo  # noqa: E402
import planner as p  # noqa: E402


def test_one_full_band_stream():
    need = p.sample_rate_gbps(4915.2, 16, False, 1)
    assert need == pytest.approx(78.6432) == p.sample_rate_gbps(2457.6, 16, True, 1)
    # 8192 sample bytes: exactly 1.2 million packets a second
    assert need * 1e9 / 8 / 8192 == pytest.approx(1.2e6)


def test_memory_rates():
    assert p.ddr(p.BOARDS["rfsoc4x2"])["raw"] == pytest.approx(153.6)
    z = p.ddr(p.BOARDS["zcu208"])
    assert z["raw_each"] == pytest.approx(85.33, abs=0.01)
    assert z["practical_each"] == pytest.approx(75.95, abs=0.01)
    assert z["practical_each"] < p.sample_rate_gbps(4915.2, 16, False, 1) < z["raw_each"]


def test_how_long_a_recording_lasts():
    text = "\n".join(p.report(p.BOARDS["rfsoc4x2"], 4915.2, 16, False, 1, 8192))
    assert "holds 437 ms" in text               # 4 GiB at 9.83 GB/s
    assert "UltraRAM 300 us" in text            # 80 blocks of 4096 x 72 bits
    assert "holds 874 ms" in "\n".join(p.report(p.BOARDS["zcu208"], 4915.2, 16, False, 1, 8192))


def test_ethernet_slots():
    e = p.ethernet(8192)
    assert (e["frame"], e["wire"]) == (64 + 8192, 64 + 8192 + 24)
    assert e["mtu"] == 8242
    assert p.ethernet(1408)["max_gbps"] == pytest.approx(94.12, abs=0.01)


@pytest.mark.parametrize("board,streams,bits,ddr_ok,eth_ok", [
    ("rfsoc4x2", 1, 16, True, True),
    ("rfsoc4x2", 2, 16, False, False),          # 157.3 Gb/s is over the raw 153.6
    ("rfsoc4x2", 2, 12, True, False),
    ("rfsoc4x2", 2, 8, True, True),
    ("zcu208", 2, 16, False, False),            # under 170.7 raw, over 151.9 practical
])
def test_verdicts(board, streams, bits, ddr_ok, eth_ok):
    text = "\n".join(p.report(p.BOARDS[board], 4915.2, bits, False, streams, 8192))
    memory, net = text.split("Ethernet")
    assert ("DOES NOT FIT" not in memory) == ddr_ok
    assert ("DOES NOT FIT" not in net) == eth_ok


def test_fifo_rides_through_a_refresh():
    _, level = fifo.fill_levels(78.6432, 153.6)
    # While the memory refreshes, the FIFO takes everything that arrives: 350 ns of 9.83 bytes/ns.
    assert 3400 < level.max() < 4200
    # Between refreshes only the periodic reads stop the memory: 60 ns of 9.83 bytes/ns.
    t, _ = fifo.fill_levels(78.6432, 153.6)
    quiet = (t > 2000) & (t < 7000)
    assert level[quiet].max() == pytest.approx(60 * 9.8304, rel=0.05)
    _, over = fifo.fill_levels(150.0, 153.6)
    assert over[-1] > 5 * level.max()           # the average does not fit, so it never stops growing


def test_capture_check():
    import capture_check as c

    assert c.find_repeat(c.demo("good")) is None
    assert c.find_repeat(c.demo("repeat")) == 8192
    assert c.counter_holes(c.demo("counter")) == [(40000, 4096)]
    stuck = c.demo("good").copy()
    stuck[5::8] = 0
    assert c.stuck_lanes(stuck) == [5]
    clipped = c.demo("good").copy()
    clipped[100:200] = 32764                    # the largest 14-bit value, in the top bits of 16
    assert "0.15% of samples are at full scale" in c.check(clipped)
    assert "nothing at full scale" in c.check(c.demo("good"))
    # A 16-bit counter cannot see a hole of 65536 samples. The lesson says so.
    n = np.arange(3 << 16)
    assert c.counter_holes(np.delete(n, slice(70000, 70000 + 65536)).astype(np.uint16).astype(np.int16)) == []
