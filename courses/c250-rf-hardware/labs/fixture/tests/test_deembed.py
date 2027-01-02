# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C250_SRC", "work")), str(LAB), str(LAB.parent)]
import deembed as de  # noqa: E402
import make_data as md  # noqa: E402
import networks as nw  # noqa: E402
import touchstone as ts  # noqa: E402

F = md.F
DEVICE = nw.to_s(md.device(F))
LEFT, RIGHT = nw.to_s(md.half(F)), nw.to_s(md.mirror(md.half(F)))
BOARD = nw.to_s(nw.chain(md.half(F), md.device(F), md.mirror(md.half(F))))
db = lambda x: 20 * np.log10(np.abs(x))


def test_round_trip():
    assert np.allclose(de.t_to_s(de.s_to_t(DEVICE)), DEVICE)


def test_t_matrices_multiply_like_the_hardware():
    whole = de.t_to_s(de.s_to_t(LEFT) @ de.s_to_t(DEVICE) @ de.s_to_t(RIGHT))
    assert np.allclose(whole, BOARD)


def test_exact_when_the_fixture_is_known():
    assert np.allclose(de.deembed(BOARD, LEFT, RIGHT), DEVICE, atol=1e-6)


def test_left_and_right_are_not_interchangeable():
    lop = nw.to_s(nw.line(F, 70, 0.02, 3.0))
    whole = de.t_to_s(de.s_to_t(lop) @ de.s_to_t(DEVICE))
    nothing = np.zeros_like(lop)
    nothing[:, 0, 1] = nothing[:, 1, 0] = 1
    assert np.allclose(de.deembed(whole, lop, nothing), DEVICE, atol=1e-6)


def test_split_thru_halves_loss_and_phase():
    thru = ts.read(LAB / "data" / "thru.s2p").s
    half = de.split_thru(F, thru)
    assert np.allclose(half[:, 1, 0] ** 2, thru[:, 1, 0], atol=1e-9)
    assert abs(np.diff(np.unwrap(np.angle(half[:, 1, 0])))).max() < 0.2      # no jumps of half a turn


def passband(name):
    board, thru = ts.read(LAB / "data" / "board.s2p").s, ts.read(LAB / "data" / f"{name}.s2p").s
    half = de.split_thru(F, thru)
    d = de.deembed(board, half, half)
    i = (F >= 3.5e9) & (F <= 4.0e9)
    return db(d[i, 1, 0]), db(DEVICE[i, 1, 0]), d


def test_the_right_thru_gives_the_device():
    got, true, _ = passband("thru")
    assert np.abs(got - true).max() < 0.15


def test_the_wrong_thru_gives_a_filter_with_gain():
    got, _, d = passband("thru-old")
    assert got.max() > 0
    assert max(np.linalg.svd(x, compute_uv=False)[0] for x in d) > 1.02
