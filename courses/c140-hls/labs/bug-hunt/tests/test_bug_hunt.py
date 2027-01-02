# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 13: what a better test bench asks."""
from __future__ import annotations

import functools

import hlslab


# Two of the sanitizers that Vitis HLS offers as well. Not the whole "undefined" group: AMD's open ap_int
# headers shift negative numbers left, which it would report.
SANITIZE = ["-fsanitize=address,signed-integer-overflow", "-g"]


@functools.lru_cache(maxsize=None)
def program():
    return hlslab.build(__file__, ["tb_hard.cpp"], flags=SANITIZE)


def ask(name: str):
    done = program()(name)
    return done, done.stdout.split()


def test_shipped_bench_passes() -> None:
    done = hlslab.build(__file__, ["tb_shipped.cpp"])()
    assert done.returncode == 0, done.stdout


def test_half_has_no_offset() -> None:
    _, out = ask("half")
    assert abs(float(out[0])) < 0.001, (
        f"over all inputs the output is {float(out[0]):+.2f} LSB off on average. An error that always has the same sign is "
        "a constant added to the signal, and a constant is a line at 0 Hz")


def test_blocks_are_independent() -> None:
    _, out = ask("block_mean")
    assert [int(v) for v in out] == [8192, 8192, 0], f"blocks of 0.25, 0.25 and 0 must give 8192, 8192, 0. Got {out}"


def test_magnitude_of_the_corner() -> None:
    done, out = ask("magnitude")
    assert out == ["2147483648"] and not done.stderr, (
        f"I = Q = -32768 must give 2^31 = 2147483648, got {out[0]}. The sanitizer says:\n" + (done.stderr.splitlines() or ["(nothing)"])[0])


def test_largest_step_stays_in_its_block() -> None:
    done, out = ask("largest_step")
    assert done.returncode == 0 and out == ["0"], (
        "64 equal samples have no step. The sanitizer says:\n" + "\n".join(done.stderr.splitlines()[:3]))
