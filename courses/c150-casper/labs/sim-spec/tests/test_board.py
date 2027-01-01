# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The simulated board, the small client and the .fpg reader. With casperfpga installed, the same
calls run on CASPER's library too, and must give the same answers."""
import struct

import pytest

from fpg import describe, make_fpg, parse_fpg
from minicasper import MiniCasper, connect, to_bits, to_number
from specboard import RUNNING, FakeTransport, RealClock, SpecBoard, VirtualClock, to_bus


def test_practice_file_has_the_published_register_map():
    fpg = parse_fpg(make_fpg())
    sizes = [size for _, size in fpg.registers.values()][:10]
    assert sizes == [0x40000] * 2 + [0x800] * 8 and fpg.registers["sys"][0] % 32 == 0
    assert fpg.meta["bitfield_snapshot_ss"]["tag"] == "casper:snapshot" and "fftsize=11" in describe(fpg)


@pytest.mark.parametrize("bad, why", [(b"<html>404</html>", "kcpfpg"), (make_fpg()[:2000], "quit"),
                                      (make_fpg().replace(b"\tq2\t", b"\tq1\t"), "two registers")])
def test_damaged_files_are_named(bad, why):
    with pytest.raises(ValueError, match=why):
        parse_fpg(bad)


def test_bytes_on_the_bus_and_after_the_library(make):
    """Top half at the low address, each half low byte first. The library turns each half round: big-endian."""
    assert to_bus([0x0123456789ABCDEF], 64) == bytes.fromhex("67452301" "efcdab89")
    _, fpga = make()
    assert fpga.is_little_endian and fpga._flip(to_bus([0x0123456789ABCDEF], 64)) == bytes.fromhex("0123456789abcdef")


def test_reads_and_writes(make):
    _, fpga = make()
    assert fpga.read_uint("sys_board_id") == 166 and "q8" in fpga.listdev() and fpga.test_connection()
    fpga.write_int("acc_len", -1)
    assert (fpga.read_uint("acc_len"), fpga.read_int("acc_len")) == (0xFFFFFFFF, -1)
    with pytest.raises(ValueError, match="Verification of write"):
        fpga.write_int("sync_cnt", 5)
    with pytest.raises(RuntimeError):
        fpga.read_uint("no_such_register")


def test_register_fields(make):
    _, fpga = make()
    reg = fpga.registers.snapshot_ctrl
    reg.write(start="toggle")
    assert reg.read()["data"] == {"start": 1}
    reg.write(start=0)
    fpga.registers.adc_chan_sel.write(reg=7)                 # two bits wide: limited to 3, without a word
    assert fpga.registers.adc_chan_sel.read()["data"]["reg"] == 3
    with pytest.raises(ValueError, match="negative"):
        fpga.registers.adc_chan_sel.write(reg=-1)
    with pytest.raises(ValueError, match="not found"):
        fpga.registers.adc_chan_sel.write(gain=1)


def test_fixed_point_casts():
    assert to_number(0xFFFF8000, 16, 15, True) == -1.0 and to_number(0x8000, 16, 15, False) == 1.0
    assert to_bits(0.5, 18, 17, True) == 1 << 16 and to_bits(1.5, 18, 17, True) == (1 << 17) - 1
    assert to_number(to_bits(-0.25, 18, 17, True), 18, 17, True) == -0.25


def test_first_sync_after_4_37_s_and_a_long_first_accumulation(make):
    board, fpga = make()
    board.clock.sleep(1.0)                                   # by now the counter is past acc_len * 256
    fpga.write_int("acc_len", 1 << 18)
    fpga.write_int("cnt_rst", 1), fpga.write_int("cnt_rst", 0)
    board.clock.sleep(3.3)
    assert (fpga.read_uint("sync_cnt"), fpga.read_uint("acc_cnt")) == (0, 0)
    board.clock.sleep(0.4)
    assert (fpga.read_uint("sync_cnt"), fpga.read_uint("acc_cnt")) == (1, 1) and board.spectra > 16 << 18
    board.clock.sleep(0.3)
    assert fpga.read_uint("acc_cnt") == 2 and board.spectra == 1 << 18


def test_shorter_length_without_a_reset_waits_for_the_counter_to_wrap(make):
    board, fpga = make()
    fpga.write_int("acc_len", 1 << 20)
    fpga.write_int("cnt_rst", 1), fpga.write_int("cnt_rst", 0)
    board.clock.sleep(6.3)
    n = fpga.read_uint("acc_cnt")
    fpga.write_int("acc_len", 1 << 12)
    board.clock.sleep(15)
    assert fpga.read_uint("acc_cnt") == n
    board.clock.sleep(3)
    assert fpga.read_uint("acc_cnt") > n + 100


def test_snapshot_needs_arming_and_a_trigger(make):
    board, fpga = make()
    hi, lo = fpga.snapshots.bitfield_snapshot_ss, fpga.snapshots.bitfield_snapshot1_ss
    assert fpga.read_uint("bitfield_snapshot_ss_status") == RUNNING       # never armed: it looks busy
    with pytest.raises(RuntimeError, match="Returned 0 bytes"):
        hi.read_raw(timeout=0.2)
    hi.arm(), lo.arm()
    fpga.registers.snapshot_ctrl.write(start="pulse")
    raw = hi.read_raw(arm=False)[0]
    assert raw["length"] == 262144 == len(raw["data"])
    assert board.capture["bitfield_snapshot"]["start"] == board.capture["bitfield_snapshot1"]["start"]


def test_a_second_client_reads_registers_by_name_only(make, fpg_file):
    board, first = make()
    second = MiniCasper("sim", FakeTransport, board=board)
    assert second.read_uint("sys_board_id") == 166 and not hasattr(second.registers, "acc_len")
    second.get_system_information(fpg_file)
    assert second.registers.acc_len.read_uint() == 0


def test_same_answers_from_casperfpga(fpg_file):
    casperfpga = pytest.importorskip("casperfpga")
    answers = []
    for make_client in (lambda b: casperfpga.CasperFpga("sim", transport=FakeTransport, board=b), lambda b: MiniCasper("sim", FakeTransport, board=b)):
        fpga = make_client(SpecBoard(RealClock()))
        fpga.upload_to_ram_and_program(fpg_file)
        fpga.registers.adc_chan_sel.write(reg=7)
        fpga.registers.snapshot_ctrl.write(start="pulse")
        snap = fpga.snapshots.bitfield_snapshot_ss
        try:
            snap.read_raw(timeout=0.2)
        except RuntimeError as e:
            said = str(e)
        answers.append((fpga.is_little_endian, fpga.listdev(), fpga.read_uint("adc_chan_sel"), fpga.read("sys", 32)[:20],
                        fpga.registers.snapshot_ctrl.read()["data"], snap.length_bytes, said))
        with pytest.raises(ValueError, match="Verification of write to sync_cnt at offset 0 failed"):
            fpga.write_int("sync_cnt", 5)
    assert answers[0] == answers[1]


def test_a_clock_that_stopped(make):
    board, fpga = make(hz=0)
    assert fpga.estimate_fpga_clock() == 0 and fpga.read_uint("sys_board_id") == 166 and fpga.test_connection()
    assert isinstance(board.clock, VirtualClock) and struct.calcsize(">Q") == 8 and connect(board).is_running()
