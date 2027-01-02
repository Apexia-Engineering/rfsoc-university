# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How fast is the hardware, honestly? Arithmetic you can defend in a review.

Reference answer for F8 module 7.
"""
from __future__ import annotations

from math import ceil, inf


def fpga_rate(clock_hz: float, samples_per_clock: float) -> float:
    """Samples per second once the pipeline is full."""
    return clock_hz * samples_per_clock


def fpga_block_time(n: int, clock_hz: float, samples_per_clock: float, latency: int) -> float:
    """Seconds from the first sample going in to the last result coming out."""
    return (latency + ceil(n / samples_per_clock) - 1) / clock_hz


def offload_time(n: int, compute: float, link_bytes_per_s: float, overhead: float, bytes_per_sample: int = 2) -> float:
    """Seconds for a processor to hand over a block, have it filtered and get it back.

    The transfers overlap with the filter in a streaming design, so the slowest
    of the three sets the pace. The overhead is the time to set up a transfer.
    """
    one_way = n * bytes_per_sample / link_bytes_per_s
    return overhead + max(compute, one_way)


def break_even(cpu_rate: float, link_rate: float, overhead: float) -> float:
    """Block length, in samples, where handing the work over costs the same as doing it.

    The processor takes n / cpu_rate. The offload takes overhead + n / link_rate,
    where link_rate is the slower of the link and the filter, in samples per second.
    """
    gain = 1 / cpu_rate - 1 / link_rate
    return overhead / gain if gain > 0 else inf
