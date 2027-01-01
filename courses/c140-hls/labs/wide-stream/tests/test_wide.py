# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 11: eight samples per clock against a model that does one at a time."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import hlslab  # noqa: E402
import measure  # noqa: E402
import model  # noqa: E402
import rates  # noqa: E402


def test_taps_header_is_the_model() -> None:
    assert hlslab.source(LAB, "wide_taps.h").read_text() == model.taps_header(), "run `python3 model.py --taps src/wide_taps.h`"


@pytest.mark.parametrize("tone, lo", [(420.0, 400.0), (-900.0, -930.0), (30.0, 0.0)])
def test_one_tone_gives_one_line(tone: float, lo: float) -> None:
    i, q = model.tone(tone, 0.5, 8 * 1024)
    got = measure.lines(measure.kernel(i, q, model.tuning_word(lo))[32:], model.CLOCK)
    assert got, f"a tone at {tone} MHz with the oscillator at {lo} MHz disappeared: nothing above -60 dBFS"
    f, level = got[0]
    assert abs(f - (tone - lo)) < 0.1 and level > -6.5, (
        f"expected {tone - lo:.1f} MHz at -6 dBFS, got {f:.1f} MHz at {level:.1f} dBFS. The lanes are not in "
        "order, or they do not share one running phase")
    assert len(got) == 1, f"one tone in, {len(got)} lines out: {[(round(a, 1), round(b, 1)) for a, b in got]}"


def test_bit_exact(tmp_path: Path) -> None:
    rng = np.random.default_rng(11)
    i, q = rng.integers(-2**15, 2**15, (2, 8 * 512))
    model.write_vectors(tmp_path, i, q, model.tuning_word(-611.7))
    done = measure.program()(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_rates() -> None:
    K = rates.Kernel
    assert K(307.2).lost == 0
    assert K(2457.6).lost == pytest.approx(0.875)
    assert K(2457.6, lanes=8).lost == 0
    k = K(307.2, block=4096, overhead=12, fifo=1024)
    assert k.lost == pytest.approx(12 / 4108)
    assert k.first_loss_us == pytest.approx(1024 / (307.2 * 12 / 4108))


def test_tone_source() -> None:
    """Step 0 is a constant. Any other step is a cosine, and so two tones, one on each side."""
    run = hlslab.build(__file__, ["tone_source.cpp", "tb_tone.cpp"])
    assert set(run(8191, 0, 20).stdout.split()) == {"1fff1fff"}
    step = round(0.15 / model.CLOCK * 2**32)
    words = np.array([int(w, 16) for w in run(8191, step, 32768).stdout.split()], dtype=np.uint32)
    i = (words & 0xFFFF).astype(np.uint16).astype(np.int16) / 2**15
    q = (words >> 16).astype(np.uint16).astype(np.int16) / 2**15
    (f1, a1), (f2, a2) = sorted(measure.lines(i + 1j * q, model.CLOCK))
    assert (f1, f2) == pytest.approx((-0.15, 0.15), abs=0.003)
    assert (a1, a2) == pytest.approx((-15.05, -15.05), abs=0.2)     # sqrt(2) x 0.25 is -9.03 dBFS, and half of it
