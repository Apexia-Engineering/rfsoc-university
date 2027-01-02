#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The same bytes, decoded in one right and several wrong ways. Real bytes of the simulated board.

    python3 mistakes.py
"""
from __future__ import annotations

import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "solution"), str(HERE.parent / "sim-spec")]
import decode  # noqa: E402
from fpg import make_fpg  # noqa: E402
from minicasper import connect  # noqa: E402
from specboard import SpecBoard, VirtualClock  # noqa: E402


def running_board(acc_len: int = 1 << 18, **kwargs):
    """A programmed board with a good spectrum in its BRAMs."""
    board = SpecBoard(VirtualClock(), **kwargs)
    fpga = connect(board)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "sim_spec.fpg"
        path.write_bytes(make_fpg())
        fpga.upload_to_ram_and_program(str(path))
    fpga.write_int("acc_len", acc_len)
    fpga.write_int("cnt_rst", 1), fpga.write_int("cnt_rst", 0)
    while fpga.read_uint("sync_cnt") < 1 or board.spectra != acc_len:
        board.clock.sleep(0.05)
    return board, fpga


def snapshots(board, fpga, together: bool) -> tuple[bytes, bytes]:
    hi, lo = fpga.snapshots.bitfield_snapshot_ss, fpga.snapshots.bitfield_snapshot1_ss
    if together:
        hi.arm(), lo.arm()
        fpga.registers.snapshot_ctrl.write(start="pulse")
        return hi.read_raw(arm=False, timeout=5)[0]["data"], lo.read_raw(arm=False, timeout=5)[0]["data"]
    return hi.read_raw(man_trig=True)[0]["data"], lo.read_raw(man_trig=True)[0]["data"]


if __name__ == "__main__":
    board, fpga = running_board()
    raw = fpga.read("q1", 2048)
    print("q1, first 16 bytes:", raw[:16].hex(" "))
    print("  '>256Q'  right          ", struct.unpack(">256Q", raw)[:4])
    print("  '<256Q'  wrong end first", struct.unpack("<256Q", raw)[:2])
    print("  '>512I'  half a word    ", struct.unpack(">512I", raw)[:8])
    n, spec = decode.spectrum(fpga)
    k = int(spec.argmax())
    ports = [spec[i::8] for i in range(8)]
    print(f"interleaved: peak in channel {k}, {decode.channel_mhz(k):.2f} MHz")
    joined = int(np.concatenate(ports).argmax())
    print(f"end to end:  peak in 'channel' {joined}, {decode.channel_mhz(joined):.2f} MHz")
