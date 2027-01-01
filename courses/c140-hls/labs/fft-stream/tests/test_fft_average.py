# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 9: the kernels against the capstone's golden model, bit for bit."""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import compare  # noqa: E402
import hlslab  # noqa: E402
import spectrum_model as model  # noqa: E402

N = model.NFFT


@functools.lru_cache(maxsize=None)
def program(*sources: str):
    return hlslab.build(__file__, list(sources))


def averager(avg_log2: int, *scales: float) -> np.ndarray:
    done = program("tb_average.cpp")(avg_log2, *scales)
    assert done.returncode == 0, done.stderr
    return np.array([[int(w) for w in line.split()] for line in done.stdout.splitlines()], dtype=object)


def want(scale: float, bins=np.arange(16)) -> list[int]:
    """The mean of a constant power is that power, times 2^16."""
    return [2 * round(scale * 2**22 * (b + 1) / 16) ** 2 * 2**16 for b in bins]


# ---- given: the FFT. These pass from the start.
def test_the_fft_is_the_golden_model_bit_for_bit() -> None:
    rng = np.random.default_rng(140)
    re, im = (rng.integers(-2**21, 2**21, (4, N)) for _ in range(2))
    re[1], im[1] = 2**22 - 1, -2**22                            # the largest steady input
    re[2], im[2] = 0, 0                                         # silence between two loud frames
    got, golden = compare.kernel_fft(re, im), model.fft_fixed(re, im)
    assert np.array_equal(got[0], golden[0]) and np.array_equal(got[1], golden[1])


# ---- your part: average.h
def test_bins_leave_in_natural_order() -> None:
    got = list(averager(0, 0.5)[0])
    assert np.argsort(got).tolist() == list(range(16)), (
        "the power rises with the bin number, so the 16 words must rise too. They come out as "
        f"bins {np.argsort(got).tolist()}: is the address the bin, or only the order of arrival?")


@pytest.mark.parametrize("avg_log2", [0, 3, 8])
def test_the_result_is_a_mean(avg_log2: int) -> None:
    got = sorted(averager(avg_log2, 0.25)[0])
    ratio = got[-1] / want(0.25)[-1]
    assert got == want(0.25), (
        f"2^{avg_log2} frames of a constant power: the largest word is {ratio:.6g} times what it should be. "
        "The mean of a constant is that constant, times 2^16, for every avg_log2.")


def test_a_call_forgets_the_one_before() -> None:
    first, second = averager(2, 0.5, 0.25)
    assert sorted(second) == want(0.25), "the second, quieter call still contains some of the first: what does frame 0 add to?"


def test_65536_frames_of_the_largest_power() -> None:
    got = max(averager(16, -2.0)[0])
    assert got == want(2.0)[-1], (
        f"after 65536 frames of the largest power there is, the word holds {got}, not {want(2.0)[-1]}: "
        "count the bits of a sum of 2^16 numbers of 48 bits.")


@pytest.mark.parametrize("avg_log2", [0, 2])
def test_samples_to_spectrum(tmp_path: Path, avg_log2: int) -> None:
    i, q = model.simulate([(1300.0, 0.7), (1210.0, 0.01)], N << avg_log2, seed=avg_log2)
    model.write_vectors(tmp_path, i, q, avg_log2)
    done = program("fft_average.cpp", "tb_fft_average.cpp")(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_short_twiddles_are_seen() -> None:
    """compare.py must tell a kernel with 10 fraction bits from a right one."""
    s = compare.spectra(twiddle_bits=12)
    assert -70 < compare.difference_db(s["kernel"], s["numpy"]) < -50
    assert compare.difference_db(s["golden"], s["numpy"]) < -80
