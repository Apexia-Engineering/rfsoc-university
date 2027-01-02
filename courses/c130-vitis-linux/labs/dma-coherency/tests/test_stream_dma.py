# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""stream_dma.c with AMD's AXI DMA driver, a DMA, and a cache between the two."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import c130lab  # noqa: E402
import hide  # noqa: E402
import show  # noqa: E402

SRC = os.environ.get("C130_SRC", "app")


@pytest.fixture(scope="session", params=["a53", "r5"])
def core(request):
    return request.param


@pytest.fixture(scope="session")
def dma(core):
    exe = show.program(core, SRC)
    return lambda *args: c130lab.run(exe, *map(str, args))


def test_receive_twice(dma):
    r = dma("receive")
    assert r.returncode == 0, "\n" + r.stdout + r.stderr


def test_send_twice(dma):
    r = dma("send")
    assert r.returncode == 0, "\n" + r.stdout + r.stderr


def test_a_buffer_on_its_own_lines_is_safe_from_its_neighbours(dma):
    r = dma("neighbour", 0)
    assert r.returncode == 0, "\n" + r.stdout


@pytest.mark.parametrize("offset", [4, 16, 32])
def test_a_buffer_that_shares_a_line_is_refused(dma, offset):
    assert "bad buffer" in dma("neighbour", offset).stdout, "data at both ends of this buffer would be lost"


def test_a_buffer_that_ends_inside_a_line_is_refused(dma):
    """aligned(64) takes care of the start and does nothing about the end."""
    assert dma("length", 1000).stdout.count("bad buffer") == 2, "the last line is shared with whatever the linker puts there"
    assert "bad buffer" not in dma("length", 1024).stdout


def test_a_silent_stream_ends_in_a_timeout(dma):
    r = dma("trouble", "none")
    assert "timeout" in r.stdout, r.stderr


def test_a_dma_error_is_reported(dma):
    r = dma("trouble", "decode")
    assert "failed" in r.stdout, r.stderr


# What the lesson says about each mistake, pinned down. These use the host program only.
@pytest.mark.parametrize("case,first,second", [
    ("none", "0xDEADBEEF", "0xDEADBEEF"),
    ("before", "0xDEADBEEF", "0x00010000"),   # always one block behind
    ("after", "0xDEADBEEF", None),            # wrong once, then right
    ("both", None, None),
])
def test_the_signatures_on_the_a53(case, first, second):
    lines = c130lab.run(show.program("a53"), "mistake", case).stdout.splitlines()
    for line, word in zip(lines, (first, second)):
        assert (f"Word 0 is {word}" in line) if word else (" 0 of 256" in line), line


@pytest.mark.parametrize("case", ["none", "before", "after"])
def test_marking_the_buffer_before_every_block_shows_the_mark_every_time(case):
    """Then every mistake is seen in every round, and the word no longer says which one it is."""
    lines = c130lab.run(show.program("a53"), "mistake", case, "again").stdout.splitlines()
    assert len(lines) == 2 and all("Word 0 is 0xDEADBEEF" in line for line in lines), lines
    assert c130lab.run(show.program("a53"), "mistake", "both", "again").returncode == 0


def test_after_alone_looks_right_on_the_r5():
    assert c130lab.run(show.program("r5"), "mistake", "after").returncode == 0


def test_right_the_first_time_and_stale_afterwards():
    one, two = c130lab.run(show.program("a53"), "mistake", "none", "quiet").stdout.splitlines()
    assert " 0 of 256" in one and "256 of 256" in two and "0x00010000" in two


@pytest.mark.parametrize("kind,wrong", [("a53", 16), ("r5", 8)])   # words in one cache line
def test_a_shared_buffer_loses_one_line_in_total(kind, wrong):
    assert f"{wrong} of 256 words wrong" in c130lab.run(show.program(kind), "shared", "16").stdout


def test_other_memory_hides_the_mistake():
    assert hide.stale_share(64 * 1024, 0) == 1
    assert hide.stale_share(64 * 1024, 2048 * 1024) == 0


def test_the_board_program_compiles():
    c130lab.compile_only(LAB, "app/main.c", ("axidma",))
