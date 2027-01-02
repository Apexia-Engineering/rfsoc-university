# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C250_SRC", "work")), str(LAB), str(LAB.parent)]
import balun  # noqa: E402
import model  # noqa: E402
import touchstone as ts  # noqa: E402


def test_ratio():
    assert balun.leg_ratio(0, 0) == pytest.approx(1)
    assert abs(balun.leg_ratio(1, 30)) == pytest.approx(1.122, abs=1e-3)
    assert balun.leg_ratio(0, 90) == pytest.approx(1j)


def test_cmrr_of_amds_recommended_balun():
    # UG583 asks for under 0.5 dB, under 1.5 degrees and over 30 dB. The three are one requirement.
    assert balun.cmrr_db(0.5, 1.5) == pytest.approx(30.0, abs=0.1)


@pytest.mark.parametrize("amp, phase, cmrr", [(1.0, 0.0, 24.8), (0.0, 6.6, 24.8), (1.0, 12.0, 18.5)])
def test_cmrr(amp, phase, cmrr):
    assert balun.cmrr_db(amp, phase) == pytest.approx(cmrr, abs=0.1)


@pytest.mark.parametrize("amp", [0.1, 0.5, 2.0])
@pytest.mark.parametrize("phase", [-10.0, 0.5, 4.0])
def test_hd2_formula_against_the_time_domain_model(amp, phase):
    assert balun.hd2_db(-35, amp, phase) == pytest.approx(model.hd2_dbc(amp, phase), abs=0.05)


def test_flip_changes_hd2_only_when_both_ends_are_to_blame():
    def change(amp, phase, mismatch):
        return abs(model.hd2_dbc(amp, phase, mismatch=mismatch) - model.hd2_dbc(amp, phase, mismatch=mismatch, flip=True))
    assert change(0.5, 2.0, 0.0) < 0.3          # only the balun
    assert change(0.0, 0.0, 0.1) < 0.3          # only the converter
    assert change(0.4, 0.0, 0.1) > 10           # both, and about equal


def test_flip_cannot_see_a_pure_phase_error():
    """Both ends are to blame, about equally, and the flip shows nothing."""
    balun_alone, converter_alone = model.hd2_dbc(0.0, 2.7), model.hd2_dbc(0.0, 0.0, mismatch=0.1)
    assert balun_alone == pytest.approx(converter_alone, abs=1)
    built, flipped = (model.hd2_dbc(0.0, 2.7, mismatch=0.1, flip=f) for f in (False, True))
    assert built == pytest.approx(flipped, abs=0.05)
    assert built > balun_alone + 2


def test_balance_reads_the_files():
    loss, amp, phase = balun.balance(ts.read(LAB / "data" / "wide.s3p").at(3.5e9))
    assert (loss, amp, phase) == pytest.approx((1.65, 1.0, 10.6), abs=0.05)
    loss, amp, phase = balun.balance(ts.read(LAB / "data" / "narrow.s3p").at(2.35e9))
    assert (loss, amp, phase) == pytest.approx((0.70, 0.15, 1.2), abs=0.05)


def test_insertion_loss_is_not_the_loss_of_one_leg():
    s = ts.read(LAB / "data" / "narrow.s3p").at(2.35e9)
    assert balun.balance(s)[0] < 1.0


def test_dc_block():
    assert balun.highpass_corner_hz(100e-9) == pytest.approx(15.9e3, rel=0.002)
    assert balun.highpass_corner_hz(100e-12) == pytest.approx(15.9e6, rel=0.002)
