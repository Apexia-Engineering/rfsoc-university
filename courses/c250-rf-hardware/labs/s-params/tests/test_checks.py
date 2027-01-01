# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C250_SRC", "work")), str(LAB.parent)]
import checks  # noqa: E402
import networks as nw  # noqa: E402
import touchstone as ts  # noqa: E402

DATA = LAB / "data"


def test_half_the_voltage_is_6_db_of_loss():
    assert checks.insertion_loss_db(0.5j) == pytest.approx(6.0206, abs=1e-3)


def test_loss_is_positive_and_gain_negative():
    assert checks.insertion_loss_db(0.9) > 0 > checks.insertion_loss_db(1.1)


@pytest.mark.parametrize("gamma, rl, vswr", [(0.1, 20.0, 1.222), (0.3162, 10.0, 1.925), (0.5, 6.02, 3.0), (-0.2, 13.98, 1.5)])
def test_one_reflection_two_names(gamma, rl, vswr):
    assert checks.return_loss_db(gamma) == pytest.approx(rl, abs=0.01)
    assert checks.vswr(gamma) == pytest.approx(vswr, abs=0.002)


def test_ripple_between_two_10_db_mismatches():
    assert checks.ripple_db(10, 10) == pytest.approx(1.743, abs=0.002)
    assert checks.ripple_db(20, 20) == pytest.approx(0.174, abs=0.001)


def test_a_pad_is_passive_at_every_drive():
    f = np.array([1e9, 2e9])
    s = nw.to_s(nw.pad(f, 3.0))[0]
    assert checks.max_gain(s) == pytest.approx(10 ** -0.3, rel=1e-6)


def test_lossless_line_returns_everything_and_no_more():
    s = nw.to_s(nw.line(np.array([1.3e9]), 70.0, 0.02, 2.0))[0]
    assert checks.max_gain(s) == pytest.approx(1.0, rel=1e-9)


def test_passivity_looks_at_all_ports_together():
    # Each entry is below 1, so looking at |S21| alone would pass it. Driven from both ends it makes power.
    s = np.array([[0.5, 0.6], [0.6, 0.5]])
    assert checks.max_gain(s) == pytest.approx(1.21)


def test_the_three_files():
    worst = {n: max(checks.max_gain(m) for m in ts.read(DATA / f"{n}.s2p").s) for n in ("bandpass", "adapter", "amplifier")}
    assert worst["bandpass"] < 1.0 < worst["adapter"] < 1.1
    assert worst["amplifier"] > 30


# ---- the reader itself, which every other lab in this course uses
@pytest.mark.parametrize("fmt", ["RI", "MA", "DB"])
@pytest.mark.parametrize("ports", [1, 2, 3, 4])
def test_reader_round_trip(tmp_path, fmt, ports):
    rng = np.random.default_rng(ports)
    s = 0.3 * (rng.standard_normal((5, ports, ports)) + 1j * rng.standard_normal((5, ports, ports)))
    net = ts.Network(np.arange(1, 6) * 1e9, s, 75.0)
    p = tmp_path / f"x.s{ports}p"
    ts.write(p, net, fmt)
    back = ts.read(p)
    assert np.allclose(back.s, s, atol=2e-4) and np.allclose(back.f, net.f) and back.z0 == 75.0


def test_two_port_order_is_s11_s21_s12_s22(tmp_path):
    p = tmp_path / "a.s2p"
    p.write_text("# GHz S RI R 50\n1.0  0.11 0  0.21 0  0.12 0  0.22 0\n")
    s = ts.read(p).s[0].real
    assert s[1, 0] == 0.21 and s[0, 1] == 0.12


def test_defaults_and_noise_block(tmp_path):
    p = tmp_path / "b.s2p"
    p.write_text("! no option line: GHz, MA, 50 ohms\n2 0.1 0 0.9 -90 0.9 -90 0.1 0\n4 0.1 0 0.8 180 0.8 180 0.1 0\n2 1.1 0.3 20 0.2\n4 1.4 0.4 35 0.3\n")
    net = ts.read(p)
    assert list(net.f) == [2e9, 4e9] and net.s[0, 1, 0] == pytest.approx(-0.9j, abs=1e-12)
