# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("C150_SRC", "solution"))]


@pytest.fixture
def fpg_file(tmp_path):
    from fpg import make_fpg
    path = tmp_path / "sim_spec.fpg"
    path.write_bytes(make_fpg())
    return str(path)


@pytest.fixture
def make(fpg_file):
    """A function that gives you a programmed board and a client on it, in virtual time."""
    from minicasper import connect
    from specboard import SpecBoard, VirtualClock

    def go(clock=None, **kwargs):
        board = SpecBoard(clock or VirtualClock(), **kwargs)
        fpga = connect(board)
        fpga.upload_to_ram_and_program(fpg_file)
        return board, fpga
    return go
