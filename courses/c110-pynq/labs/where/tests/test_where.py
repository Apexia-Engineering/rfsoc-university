# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import where  # noqa: E402

BOARD = where.Facts(True, True, (3, 12), where.BOARD_VENV, "4.0.0", "1.26.4", None, "aarch64")
LAPTOP = where.Facts(False, False, (3, 12), "/home/me/venv", "4.0.0", "1.26.4", "192.168.2.99", "x86_64")


def test_a_healthy_board_and_a_healthy_remote_client():
    assert where.findings(BOARD) == [] and "the board" in where.describe(BOARD)
    assert where.findings(LAPTOP) == [] and "PYNQ.remote" in where.describe(LAPTOP)


def test_ssh_without_a_login_shell():
    f = replace(BOARD, root=False, prefix="/usr", pynq=None)
    assert len(where.findings(f)) == 1 and "sudo -i" in where.findings(f)[0]


def test_not_root_and_remote_left_set():
    assert "not root" in where.findings(replace(BOARD, root=False))[0]
    assert "unset" in where.findings(replace(BOARD, remote="192.168.2.99"))[0]


def test_laptops():
    assert "fakehw" in where.findings(replace(LAPTOP, pynq=None))[0]
    assert "first real call fails" in where.findings(replace(LAPTOP, remote=None))[0]
    assert "below 2.0" in where.findings(replace(LAPTOP, numpy="2.1.0"))[-1]


def test_it_runs_on_this_machine():
    assert isinstance(where.report(), int)
