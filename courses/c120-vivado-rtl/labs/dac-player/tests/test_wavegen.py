# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The waveform maker: coherent lengths, word order, scaling, and what a click looks like."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import wavegen as w  # noqa: E402


def test_coherent_tone():
    k, real = w.coherent(1300, 16384)
    assert k == 3797 and real == pytest.approx(1299.99375)
    assert w.coherent(1300, 16128) == (3738, pytest.approx(1300.0))
    assert w.exact_lengths(1300, 1600) == [384, 768, 1152, 1536]
    assert w.coherent(1200, 1024)[0] == -96, "below the NCO is a negative count"


def test_words_round_trip_and_order():
    x = w.tone(3, 64, 0.5)
    words = w.to_words(x)
    assert np.abs(w.from_words(words) - x).max() < 1 / 32768
    assert w.to_words(np.array([0.5 - 0.25j]))[0] == 0xE0004000, "I in the low half, Q in the high half"
    b = w.beats(words, 8)
    assert len(b) == 8 and b[0] & 0xFFFFFFFF == int(words[0]) and b[0] >> 224 == int(words[7])


def test_refuses_to_clip():
    with pytest.raises(ValueError, match="back off"):
        w.to_words(w.tone(3, 64, 1.0))
    w.to_words(w.tone(3, 64, 0.99))


def test_a_closed_loop_has_one_line():
    f, db = w.spectrum(w.looped(w.tone(237, 1024, 0.3535), 1 << 16))
    (top, level), (_, second) = w.lines(f, db, 2)
    assert top == pytest.approx(w.NCO + 237 * 0.3) and level == pytest.approx(-9.03, abs=0.02)
    assert second < -100


def test_a_phase_jump_makes_a_falling_comb():
    f, db = w.spectrum(w.looped(w.tone(237 + 1 / 3, 1024, 0.3535), 1 << 18))
    found = w.lines(f, db, 5, guard=12)
    gaps = np.diff(sorted(m for m, _ in found))
    assert gaps == pytest.approx([0.3] * 4, abs=0.001), "lines at the loop rate"
    sinc = [20 * np.log10(0.3535 * abs(np.sinc(d))) for d in (1 / 3, 2 / 3, 4 / 3)]
    assert [level for _, level in found[:3]] == pytest.approx(sinc, abs=0.1)


def test_one_bad_word_makes_a_flat_comb():
    x = w.tone(237, 1024, 0.3535)
    x[0] = 0
    f, db = w.spectrum(w.looped(x, 1 << 18))
    levels = [level for _, level in w.lines(f, db, 40, guard=12)][1:]
    want = 20 * np.log10(0.3535 / 1024)
    assert max(levels) == pytest.approx(want, abs=0.1) and min(levels) == pytest.approx(want, abs=0.1)
