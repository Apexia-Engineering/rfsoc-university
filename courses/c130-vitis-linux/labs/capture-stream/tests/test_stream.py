# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The account on made-up sequences, then the C sender and the receiver over loopback."""
from __future__ import annotations

import os
import random
import re
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
SRC = os.environ.get("SRC", "solution")
sys.path[:0] = [str(LAB / "src"), str(LAB / SRC)]
from account import WRAP, Account  # noqa: E402
from relay import Mishaps  # noqa: E402


def account(seqs) -> Account:
    a = Account()
    for s in seqs:
        a.packet(s)
    return a


def test_nothing_happened():
    a = account(range(100))
    assert (a.received, a.lost, a.late, a.duplicate, a.bursts) == (100, 0, 0, 0, [])


def test_a_stream_may_start_anywhere():
    a = account(range(5000, 5010))
    assert (a.received, a.lost) == (10, 0), "packets before the first one you heard are not losses"


def test_runs_of_loss():
    a = account([0, 1, 2, 10, 11, 20])
    assert a.lost == 15 and a.bursts == [(3, 7), (12, 8)]


def test_a_late_packet_is_not_a_loss():
    a = account([0, 1, 3, 2, 4])
    assert (a.received, a.lost, a.late, a.duplicate, a.bursts) == (5, 0, 1, 0, [])


def test_a_late_packet_splits_a_hole():
    a = account([0, 10, 5])
    assert a.bursts == [(1, 4), (6, 4)] and a.lost == 8


def test_a_packet_that_comes_twice():
    a = account([0, 1, 1, 2, 0, 3])
    assert (a.received, a.lost, a.late, a.duplicate) == (4, 0, 0, 2)
    b = Account()
    assert [b.packet(s) for s in (7, 7, 9, 8, 8)] == [True, False, True, True, False]


def test_the_counter_wraps():
    a = account([WRAP - 2, WRAP - 1, 0, 1, 4])
    assert (a.received, a.lost, a.late, a.bursts) == (5, 2, 0, [(2, 2)])


def test_late_across_the_wrap():
    a = account([WRAP - 2, 0, WRAP - 1, 1])
    assert (a.received, a.lost, a.late) == (4, 0, 1)


@pytest.mark.parametrize("seed", range(5))
def test_against_a_network_that_knows_what_it_did(seed):
    m = Mishaps(burst=(0.005, 30), single=0.01, swap=0.02, twice=0.01, seed=seed)
    first, count = random.Random(seed).choice([(0, 20000), (WRAP - 7000, 20000)]), None
    first, count = first
    out = []
    for i in range(count):
        out += m.through(((first + i) % WRAP).to_bytes(4, "little"))
    got = [int.from_bytes(p, "little") for p in out]
    a = account(got)
    seen = [(s - first) % WRAP for s in got]
    span = range(seen[0], max(seen) + 1)
    assert a.received == len(set(seen)) and a.lost == len(set(span) - set(seen))
    assert a.duplicate == len(seen) - len(set(seen))


# ------------------------------------------------------------- the programs, over loopback
@pytest.fixture(scope="module")
def sender():
    out = LAB / "build" / "sender"
    out.parent.mkdir(exist_ok=True)
    run = subprocess.run([os.environ.get("CC", "cc"), "-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11", "src/sender.c", "-o", str(out)],
                         cwd=LAB, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    return out


def start(*args: str) -> tuple[subprocess.Popen, int]:
    p = subprocess.Popen([sys.executable, *args], cwd=LAB, stdout=subprocess.PIPE, text=True, env={**os.environ, "SRC": SRC})
    return p, int(re.search(r"port (\d+)", p.stdout.readline()).group(1))


@pytest.mark.parametrize("how", ["udp", "tcp"])
def test_every_sample_arrives(sender, how):
    rx, port = start("src/capture.py", how, "0", "--bind", "127.0.0.1", "--samples", "360000", "--check-ramp")
    subprocess.run([sender, "-n", "1000", "-r", "20", how, "127.0.0.1", str(port)], check=True, capture_output=True)
    text = rx.communicate(timeout=40)[0]
    assert "1000 packets, 0 lost" in text and "every sample is right" in text, text


def test_a_lost_packet_leaves_a_hole_of_its_own_size(sender):
    rx, port = start("src/capture.py", "udp", "0", "--bind", "127.0.0.1", "--samples", "720000", "--check-ramp", "--idle", "3")
    relay, entry = start("src/relay.py", "0", "127.0.0.1", str(port), "--burst", "0.004", "25", "--swap", "0.02", "--twice", "0.01")
    try:
        subprocess.run([sender, "-n", "2000", "-r", "20", "-s", str(WRAP - 1000), "udp", "127.0.0.1", str(entry)],
                       check=True, capture_output=True)
        text = rx.communicate(timeout=40)[0]
    finally:
        relay.kill()
        relay.communicate()
    received, lost, late, twice = map(int, re.search(r"(\d+) packets, (\d+) lost .*, (\d+) late, (\d+) twice", text).groups())
    zero = int(re.search(r"(\d+) left at zero", text).group(1))
    assert lost >= 25 and late and twice, text
    assert zero == (2000 - received) * 360, "every missing packet is 360 zeros, in the right place"
    assert "every sample is right" in text
