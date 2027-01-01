# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The simulated board behaves like the design it stands for, and each fault shows what it should."""
import struct

import pytest
import smoke
from minikatcp import KatcpFail, MiniFpga
from simboard import Board, escape, unescape


class Clock:
    """A clock the test moves by hand."""

    now = 0.0

    def __call__(self):
        return self.now


def programmed(fpg, fault="none", **kw):
    clock = Clock()
    board = Board(fault, clock=clock, **kw)
    board.program((fpg / "good.fpg").read_bytes())
    return board, clock


def word(board, name):
    return struct.unpack("<I", board.read(name, 0, 4))[0]


def test_escape_round_trip():
    raw = bytes(range(256))
    assert unescape(escape(raw)) == raw
    assert b" " not in escape(raw) and b"\n" not in escape(raw)
    assert escape(b"") == b"\\@" and unescape(b"\\@") == b""


def test_constants_and_adder(fpg):
    board, _ = programmed(fpg)
    assert (word(board, "sys_board_id"), word(board, "sys_rev"), word(board, "sys_rev_rcs")) == (166, 131072, 1)
    board.write("ain", 0, struct.pack("<I", 15))
    board.write("bin", 0, struct.pack("<I", 35))
    assert word(board, "sum_a_b") == 50
    board.write("ain", 0, struct.pack("<I", 0xFFFFFFFF))
    assert word(board, "sum_a_b") == 0xFFFFFFFF, "the adder saturates, it does not wrap"


def test_clock_counter_rate_and_wrap(fpg):
    board, clock = programmed(fpg)
    clock.now = 1.0
    assert word(board, "sys_clkcounter") == 245_760_000
    clock.now = 2**32 / 245.76e6 + 1e-3
    assert word(board, "sys_clkcounter") == pytest.approx(245_760, abs=2), "32 bits wrap after 17.48 s"


def test_counter_control(fpg):
    board, clock = programmed(fpg)
    clock.now = 5.0
    assert word(board, "counter_value") == 0, "it waits to be enabled"
    board.write("counter_ctrl", 0, struct.pack("<I", 1))
    clock.now = 6.0
    board.write("counter_ctrl", 0, struct.pack("<I", 0))
    clock.now = 9.0
    assert word(board, "counter_value") == 245_760_000, "it stops and holds"
    board.write("counter_ctrl", 0, struct.pack("<I", 2))
    assert word(board, "counter_value") == 0


def test_no_clock_leaves_the_bus_alive(fpg):
    board, clock = programmed(fpg, "no-clock")
    clock.now = 3.0
    board.write("sys_scratchpad", 0, struct.pack("<I", 0xDEADBEEF))
    board.write("ain", 0, struct.pack("<I", 15))
    assert word(board, "sys_scratchpad") == 0xDEADBEEF and word(board, "sys_board_id") == 166
    assert word(board, "sys_clkcounter") == 0 and word(board, "sum_a_b") == 0


def test_wrong_clock_numbers_scale_the_fabric_clock(fpg):
    board, clock = programmed(fpg)
    board.program((fpg / "zcu208.fpg").read_bytes())
    clock.now = 1.0
    assert word(board, "sys_clkcounter") == 245_760_000, "built for 250 MHz, runs at 245.76"


def test_not_programmed_and_unknown_register(fpg, board_server):
    fpga = MiniFpga("127.0.0.1", board_server())
    assert fpga.is_connected() and not fpga.is_running()
    with pytest.raises(KatcpFail, match="not programmed"):
        fpga.read_uint("sys_board_id")
    fpga.upload_to_ram_and_program(str(fpg / "good.fpg"))
    assert fpga.is_running() and len(fpga.listdev()) == 11
    with pytest.raises(KatcpFail, match="not defined"):
        fpga.read_uint("counter_control")
    fpga.close()


def test_byte_order(fpg, board_server):
    fpga = MiniFpga("127.0.0.1", board_server())
    fpga.upload_to_ram_and_program(str(fpg / "good.fpg"))
    assert fpga.is_little_endian and fpga.raw_read("sys_board_id") == b"\xa6\x00\x00\x00"
    fpga.is_little_endian = False
    assert fpga.read_uint("sys_board_id") == 2785017856 == 0xA6000000
    fpga.write_int("sys_scratchpad", 0xDEADBEEF)
    assert fpga.read_uint("sys_scratchpad") == 0xDEADBEEF, "a round trip cannot see a byte swap"
    fpga.close()


def results(port, fpg):
    fpga = MiniFpga("127.0.0.1", port)
    fpga.upload_to_ram_and_program(str(fpg))
    out = {name: ok for name, ok, _ in smoke.checks(fpga, *smoke.expected_clock(str(fpg)))}
    fpga.close()
    return out


def test_smoke_passes_on_a_healthy_board(fpg, board_server):
    assert all(results(board_server(), fpg / "good.fpg").values())


def test_smoke_fails_on_the_right_lines(fpg, board_server):
    dead = results(board_server("no-clock"), fpg / "good.fpg")
    assert [k for k, ok in dead.items() if not ok] == ["fabric clock", "adder", "counter"]
    ones = results(board_server("all-ones"), fpg / "good.fpg")
    assert ones == {"registers": True, "board ID": False, "scratchpad": False}, "it stops there"
    other = results(board_server(), fpg / "zcu208.fpg")
    assert [k for k, ok in other.items() if not ok] == ["fabric clock"]


def test_real_casperfpga(fpg, board_server):
    """The same checks through the real library, where it is installed."""
    casperfpga = pytest.importorskip("casperfpga")
    port = board_server()
    fpga = casperfpga.CasperFpga("127.0.0.1", port, transport=casperfpga.KatcpTransport)
    assert fpga.upload_to_ram_and_program(str(fpg / "good.fpg"))
    assert all(ok for _, ok, _ in smoke.checks(fpga, "rfsoc4x2", 245.76))
    assert fpga.is_little_endian
    fpga.disconnect()
