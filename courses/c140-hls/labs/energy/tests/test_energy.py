# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 1: compile the kernel and its test bench with g++ and run them."""
from __future__ import annotations

import re

import hlslab


def test_c_simulation() -> None:
    done = hlslab.build(__file__, ["energy.cpp", "tb_energy.cpp"])()
    assert done.returncode == 0, "the test bench returned a failure:\n" + done.stdout + done.stderr


def test_the_sum_is_wide_enough_and_no_wider() -> None:
    header = hlslab.source(hlslab.lab_of(__file__), "energy.h").read_text()
    bits = int(re.search(r"ap_uint<(\d+)>\s+energy_t", header).group(1))
    assert bits == 42, f"energy_t has {bits} bits. Work out the largest sum there can be, and the bits that hold it."
