# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared by the tests, your own tests and mutate.py: which files make which design, a serial line
written in Python, and one function that builds a design and runs its tests."""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

LAB = Path(__file__).resolve().parent
CPB = 16  # clocks per bit in simulation. Small, so that a test takes seconds
DEPTH = 5  # the FIFO depth in the tests. Not a power of two, on purpose
PERIOD_NS = 10

DESIGNS = {
    "uart_tx": (["uart_tx.sv"], {"CLKS_PER_BIT": CPB}),
    "uart_rx": (["uart_rx.sv"], {"CLKS_PER_BIT": CPB}),
    "fifo_sync": (["fifo_sync.sv"], {"DEPTH": DEPTH}),
    "uart_fifo": (["uart_tx.sv", "uart_rx.sv", "fifo_sync.sv", "uart_fifo.sv"], {"CLKS_PER_BIT": CPB, "DEPTH": DEPTH}),
}
# A test belongs to the design that its name starts with.
PREFIX = {"uart_tx": "tx_", "uart_rx": "rx_", "fifo_sync": "fifo_", "uart_fifo": "top_"}


def tests_for(top: str, file: Path) -> list[str]:
    """The names of the cocotb tests in `file` that belong to `top`."""
    names = [line.split("def ")[1].split("(")[0] for line in file.read_text(encoding="utf-8").splitlines() if line.startswith("async def ")]
    return [n for n in names if n.startswith(PREFIX[top])]


def build_and_run(top: str, test_file: Path, tag: str, changed: dict[str, str] | None = None) -> list[str]:
    """Build `top`, run its tests from `test_file`, and return the names of those that failed.
    `changed` maps a file name to another path, relative to the lab: that is how a mutant gets in."""
    import f1lab

    files, parameters = DESIGNS[top]
    sources = [f"../uart/{changed[f]}" if changed and f in changed else f for f in files]
    sys.path[:0] = [str(test_file.parent), str(LAB)]  # cocotb hands this list to the simulator
    results = LAB / "build" / os.environ.get("F1_SRC", "rtl") / tag / "results.xml"
    results.unlink(missing_ok=True)
    try:
        f1lab.run(LAB, sources, top, test_file.stem, parameters=parameters, tag=tag, testcase=tests_for(top, test_file))
    except (SystemExit, Exception):  # noqa: BLE001  the runner raises either; the XML says which test
        if not results.exists():
            raise
    finally:
        del sys.path[:2]
    return [t.get("name", "?") for t in ET.parse(results).iter("testcase") if t.find("failure") is not None or t.find("error") is not None]


# ---------------------------------------------------------------- a serial line in Python
async def send_frame(line, byte: int, bit_ns: float = CPB * PERIOD_NS, stop: int = 1) -> None:
    """One 8N1 frame on `line`. bit_ns may be anything: the far end has its own clock."""
    from cocotb.triggers import Timer

    for b in [0, *[(byte >> i) & 1 for i in range(8)], stop]:
        line.value = b
        await Timer(round(bit_ns * 1000), unit="ps")
    line.value = 1


async def read_frame(line, bit_ns: float = CPB * PERIOD_NS) -> int:
    """Wait for a start bit on `line`, read the frame by the middle of each bit, return the byte."""
    from cocotb.triggers import FallingEdge, Timer

    await FallingEdge(line)
    await Timer(round(bit_ns * 500), unit="ps")
    bits = []
    for i in range(10):
        if i:
            await Timer(round(bit_ns * 1000), unit="ps")
        bits.append(int(line.value))
    assert bits[0] == 0 and bits[9] == 1, f"not a frame: the ten bits were {bits}"
    return sum(b << i for i, b in enumerate(bits[1:9]))


async def reset(dut, **inputs: int) -> None:
    """Start the clock, set the inputs, and hold reset for three clocks."""
    import f1lab

    await f1lab.start(dut, cycles=3, period_ns=PERIOD_NS, **inputs)
