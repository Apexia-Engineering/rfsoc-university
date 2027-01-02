# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 15: clock plans for converter streams, and the order of samples in a beat."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("F7_SRC", "work"))]

import plan  # noqa: E402
import words  # noqa: E402


def adc_word(volts: np.ndarray) -> np.ndarray:
    """A 14-bit converter's output, left-justified in 16 bits: full scale is +-1."""
    return (np.clip(np.round(volts * 8192), -8192, 8191).astype(np.int64) * 4).astype(np.int16)


def pack(samples: np.ndarray, n: int) -> list[int]:
    """What the converter puts on TDATA: sample 0 in the lowest word."""
    raw = samples.astype("<i2").tobytes()
    return [int.from_bytes(raw[i : i + 2 * n], "little") for i in range(0, len(raw), 2 * n)]


def test_base_overlay_plan() -> None:
    """4915.2 MSPS decimated by 2 is 2457.6 million words a second: 8 words at 307.2 MHz."""
    opts = dict((w, (mhz, bits)) for w, mhz, bits in plan.options(4915.2, 2))
    assert opts[8] == (pytest.approx(307.2), 128)
    assert min(opts) == 5, "4 words would need 614.4 MHz, just over the 614 MHz limit"


def test_quad_tile_doubles_the_words() -> None:
    assert plan.data_rate(2457.6, 8, interleaved=True) == pytest.approx(614.4)


def test_order_of_samples() -> None:
    assert list(words.unpack([0x0004_0003_0002_0001, 0x0008_0007_0006_0005], 4)) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_words_are_signed() -> None:
    assert list(words.unpack([0x8000_FFFC_0004_7FFC], 4)) == [32764, 4, -4, -32768]


def test_interleaved_iq() -> None:
    assert list(words.unpack_iq([0x0014_0004_000A_0002], 4)) == [2 + 10j, 4 + 20j]


@pytest.mark.parametrize("n", [1, 4, 8, 12])
def test_a_tone_survives(n: int) -> None:
    """A tone at 0.4 of full scale must come back as one line, at the right level."""
    k, size = 101, 4800
    x = 0.4 * np.cos(2 * np.pi * k * np.arange(size) / size)
    got = words.unpack(pack(adc_word(x), n), n)
    spec = np.abs(np.fft.rfft(got / 32768)) / (size / 2)
    assert np.argmax(spec) == k
    spec[k] = 0
    assert 20 * np.log10(spec.max() / 0.4) < -70, "there are lines besides the tone: are the samples in order?"
    assert words.dbfs(got) == pytest.approx(20 * np.log10(0.4), abs=0.01)


def test_low_two_bits_are_empty() -> None:
    """14 bits in a 16-bit word: every value is a multiple of 4. That is a quick check on real data."""
    x = adc_word(0.9 * np.sin(np.arange(1000)))
    assert np.all(words.unpack(pack(x, 8), 8) % 4 == 0)
