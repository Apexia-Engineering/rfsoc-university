# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""clocks_up() against the simulated board. SRC=app tests the learner's file."""
from __future__ import annotations

import ctypes as C
import os
import subprocess
from pathlib import Path

import pytest

import plan_files

LAB = Path(__file__).resolve().parent.parent
SRC = os.environ.get("SRC", "solution")
OK, SPI_ERROR, NO_LMK, LMK_UNLOCKED, NO_LMX, LMX_UNLOCKED = range(6)
NONE, NO_SPI, NOBODY, LMK_DEAD, DAC_LMX_DEAD, NO_10MHZ = range(6)
LMK, LMX_ADC, LMX_DAC = range(3)
LOG = 1024


class Bus(C.Structure):
    _fields_ = [("transfer", C.c_void_p), ("sleep_ms", C.c_void_p), ("ctx", C.c_void_p)]


class Plan(C.Structure):
    _fields_ = [("lmk", C.POINTER(C.c_uint32)), ("lmk_count", C.c_size_t),
                ("lmx", C.POINTER(C.c_uint32)), ("lmx_count", C.c_size_t), ("timeout", C.c_uint)]


class Report(C.Structure):
    _fields_ = [("cs", C.c_int), ("waited_ms", C.c_uint), ("on_reference", C.c_int)]


class Board(C.Structure):
    _fields_ = [("fault", C.c_int), ("seed", C.c_uint), ("now_ms", C.c_long), ("lmk", C.c_uint8 * 0x2000),
                ("lmk_start", C.c_long), ("lmx", C.c_uint16 * 128 * 2), ("lmx_ok", C.c_long * 2),
                ("lmx_since", C.c_long * 2), ("lmx_words", C.c_uint * 2), ("log", C.c_uint32 * LOG),
                ("log_ms", C.c_uint32 * LOG), ("log_count", C.c_uint)]


@pytest.fixture(scope="module")
def lib():
    out = LAB / "build" / f"clockup-{SRC}.so"
    out.parent.mkdir(exist_ok=True)
    run = subprocess.run([os.environ.get("CC", "cc"), "-shared", "-fPIC", "-O1", "-Wall", "-Wextra", "-std=gnu11",
                          *(["-Werror"] if SRC == "solution" else []), "-Iapp", f"{SRC}/clockup.c", "sim/board.c", "-o", str(out)],
                         cwd=LAB, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    so = C.CDLL(str(out))
    so.lmk_out_mhz.restype = so.lmx_out_mhz.restype = C.c_double
    return so


def start(lib, fault=NONE, seed=0):
    board, report = Board(), Report()
    lib.board_init(C.byref(board), fault, seed)
    bus = Bus(C.cast(lib.board_transfer, C.c_void_p), C.cast(lib.board_sleep, C.c_void_p), C.addressof(board))
    lmk, lmx = plan_files.lmk(), plan_files.lmx()
    plan = Plan((C.c_uint32 * len(lmk))(*lmk), len(lmk), (C.c_uint32 * len(lmx))(*lmx), len(lmx), 500)
    return lib.clocks_up(C.byref(bus), C.byref(plan), C.byref(report)), report, board


def writes(board, cs):
    """The words written to one chip, in order, with the time of each."""
    return [(w & 0xFFFFFF, t) for w, t in zip(board.log[:board.log_count], board.log_ms) if w >> 24 == cs and not w & 0x800000]


def test_a_good_board_comes_up(lib):
    result, report, board = start(lib)
    assert all(lib.board_locked(C.byref(board), cs) for cs in range(3)), "a chip is not locked"
    assert result == OK and report.cs == -1
    assert lib.lmk_out_mhz(C.byref(board)) == pytest.approx(245.76)
    assert [lib.lmx_out_mhz(C.byref(board), i) for i in (0, 1)] == pytest.approx([491.52, 491.52])
    assert board.log_count < LOG


def test_it_works_on_every_morning(lib):
    """The 10 ms are for this: without them one start in three picks a wrong band."""
    for seed in range(9):
        result, _, board = start(lib, seed=seed)
        assert result == OK and lib.board_locked(C.byref(board), LMX_ADC) and lib.board_locked(C.byref(board), LMX_DAC)


def test_no_synthesizer_before_the_lmk_is_locked(lib):
    _, _, board = start(lib)
    first = min(t for _, t in writes(board, LMX_ADC) + writes(board, LMX_DAC))
    assert first >= 40, "a synthesizer was programmed while its input clock was still settling"


def test_the_sequence_that_ti_asks_for(lib):
    _, _, board = start(lib)
    for cs in (LMX_ADC, LMX_DAC):
        w = writes(board, cs)
        words = [x for x, _ in w]
        assert words[0] == 0x000002 and words[1] & 2 == 0, "reset, then release it"
        assert words[2:115] == plan_files.lmx(), "the file, R112 first and R0 last"
        again = [t for x, t in w[115:] if x >> 16 == 0 and x & 8]
        assert again and again[-1] - w[114][1] >= 10, "R0 once more with FCAL_EN, at least 10 ms later"
        assert len(again) == 1, "every write of R0 with FCAL_EN set starts a calibration: clear it while you read back"


def test_registers_are_left_as_the_file_wants_them(lib):
    _, _, board = start(lib)
    assert board.lmk[0x16E] == 0x13, "the Status_LD2 pin, and the lock LED on it, has to show lock again"
    for i in (0, 1):
        assert board.lmx[i][0] == 0x241C and board.lmx[i][36] == 320


@pytest.mark.parametrize("fault, result, cs", [
    (NO_SPI, SPI_ERROR, LMK), (NOBODY, NO_LMK, LMK), (LMK_DEAD, LMK_UNLOCKED, LMK), (DAC_LMX_DEAD, LMX_UNLOCKED, LMX_DAC)])
def test_it_says_what_is_broken(lib, fault, result, cs):
    got, report, _ = start(lib, fault)
    assert (got, report.cs) == (result, cs)


def test_a_missing_reference_is_reported_and_not_fatal(lib):
    assert start(lib)[1].on_reference == 1
    result, report, board = start(lib, NO_10MHZ)
    assert result == OK and report.on_reference == 0
    assert board.lmk[0x16E] == 0x13


@pytest.mark.parametrize("chips, bound, code", [
    (("lmk04828", "lmx2594", "lmx2594"), None, 0), (("lmk04828", "lmx2594", "lmx2594"), 0, 0), (("lmk04828", "lmx2594"), None, 1)])
def test_the_script_that_makes_the_device_files(tmp_path, chips, bound, code):
    """On a made-up /sys. Without it there is no /dev/spidev1.0 after a cold start, and clockup has nothing to open."""
    devices, driver = tmp_path / "bus/spi/devices", tmp_path / "bus/spi/drivers/spidev"
    driver.mkdir(parents=True)
    for n, name in enumerate((*chips, "dh2228fv")):
        (devices / f"spi1.{n}/of_node").mkdir(parents=True)
        (devices / f"spi1.{n}/of_node/compatible").write_bytes(f"ti,{name}".encode() + b"\0")
        (devices / f"spi1.{n}/driver_override").write_text("(null)\n")
    if bound is not None:
        (devices / f"spi1.{bound}/driver").symlink_to(driver)
    run = subprocess.run(["sh", "board/bind_spidev.sh", str(tmp_path)], cwd=LAB, capture_output=True, text=True)
    assert run.returncode == code, run.stderr
    given = [(devices / f"spi1.{n}/driver_override").read_text().strip() == "spidev" for n in range(len(chips) + 1)]
    assert given == [n != bound for n in range(len(chips))] + [False], "the clock chips, and no other device"
