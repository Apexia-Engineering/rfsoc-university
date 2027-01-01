# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The golden model against plain NumPy, and the acceptance tests against runs with known faults."""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

import acceptance
import regs
import spectrum_model as model

CAP = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------------ arithmetic
def test_round_half_to_even():
    v = np.array([-6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6])
    #        /4: -1.5 -1.25 -1 -0.75 -0.5 -0.25 0 0.25 0.5 0.75 1 1.25 1.5
    assert model.round_even_shift(v, 2).tolist() == [-2, -1, -1, -1, 0, 0, 0, 0, 0, 1, 1, 1, 2]
    wide = np.arange(-4096, 4096)
    assert np.array_equal(model.round_even_shift(wide, 5), np.round(wide / 32))   # np.round is half to even


def test_rounding_has_no_bias():
    v = np.arange(-(1 << 12), 1 << 12)
    assert np.mean(model.round_even_shift(v, 1) - v / 2) == 0.0
    half_up = (v + 1) >> 1
    assert np.mean(half_up - v / 2) == 0.25          # what "add half and drop" would do


def test_window_is_a_periodic_hann():
    w = model.hann(4096)
    assert w[0] == 0 and w[2048] == 65535 and w.max() == 65535
    assert np.array_equal(w[1:], w[1:][::-1])        # symmetric about the middle sample
    assert model.coherent_gain() == pytest.approx(0.5, abs=1e-7)
    assert model.enbw_bins() == pytest.approx(1.5, abs=1e-5)


@pytest.mark.parametrize("n", [16, 64, 256, 4096])
def test_fft_matches_numpy(n):
    """Within one last bit RMS of rounding, plus 2e-5 of the signal for the 18-bit twiddles."""
    rng = np.random.default_rng(n)
    i, q = rng.integers(-32768, 32768, (2, 8, n))
    re, im = model.fft_fixed(*model.apply_window(i, q))
    exact = np.fft.fft((i + 1j * q) / 2**15 * model.hann(n) / 2**16, axis=-1) / n * 2**22

    def rms(v):
        return float(np.sqrt(np.mean(np.abs(v) ** 2)))
    assert rms(re + 1j * im - exact) < math.hypot(1.0, 2e-5 * rms(exact))


def test_nothing_overflows():
    """Inputs that push hardest on the formats stay inside them."""
    n = np.arange(256)
    hi, lo = 32767, -32768
    turn = np.exp(2j * np.pi * 37.3 * n / 256)
    for i, q in [(np.full(256, lo), np.full(256, lo)), (np.where(n % 2, hi, lo),) * 2,
                 (np.where(turn.real > 0, hi, lo), np.where(turn.imag > 0, hi, lo))]:
        re, im = model.fft_fixed(*model.apply_window(i, q))
        assert max(np.abs(re).max(), np.abs(im).max()) < 2**23
        assert model.power(re, im).max() < 2**47


# -------------------------------------------------------------------- levels and axes
def test_full_scale_tone_on_a_bin_reads_0_dbfs():
    for k in (100, 4000):
        i, q = model.simulate([(float(model.bin_to_mhz(k)), 0.9999)], 4096, noise_dbfs=None)
        avg = model.measure(i, q)
        assert model.peak_bin(avg) == k
        assert model.to_dbfs(avg)[k] == pytest.approx(0, abs=0.01)


def test_numeric_floor_and_spurs():
    """The chain's own errors, with no noise in the samples: what it can never get below."""
    i, q = model.simulate([(1300.0, 0.9999)], 4096, noise_dbfs=None)
    s = model.spectrum(model.measure(i, q))
    far = np.abs(s.mhz - 1300) > 5
    assert s.dbfs[far].max() < -104
    assert 10 * math.log10(np.mean(10 ** (s.dbfs[far] / 10))) < -124


def test_axis():
    assert model.bin_to_mhz(0) == 1228.8
    assert model.bin_to_mhz(1) == pytest.approx(1228.875)
    assert model.bin_to_mhz(4095) == pytest.approx(1228.725)
    assert model.mhz_to_bin(1300.0) == 949 and model.mhz_to_bin(1228.725) == 4095
    s = model.spectrum(np.ones(4096, dtype=np.uint64))
    assert np.all(np.diff(s.mhz) > 0) and s.mhz[0] == pytest.approx(1228.8 - 153.6)
    assert s.rbw_khz == pytest.approx(112.5, abs=0.01)
    assert s.passband.sum() == 3277                  # 245.76 MHz / 75 kHz, and one more for both ends


def test_average_is_a_mean_whatever_k():
    """A steady tone reads the same for every AVG_LOG2, and 2^16 frames of the largest power fit."""
    i, q = model.simulate([(1300.0, 0.5)], 64 * 16, noise_dbfs=None)
    readings = [model.to_dbfs(model.measure(i, q, k, 64)).max() for k in range(5)]
    assert max(readings) - min(readings) < 0.3
    largest = 2 * (2**23) ** 2
    assert largest * 2**16 < 2**64
    p = np.full((4, 16), largest, dtype=np.int64)
    assert np.all(model.average(p, 2) == np.uint64(largest) << np.uint64(16))


def test_measure_agrees_with_the_step_by_step_functions():
    rng = np.random.default_rng(7)
    i, q = rng.integers(-30000, 30000, (2, 8 * 64))
    frames = model.power(*model.fft_fixed(*model.apply_window(i.reshape(8, 64), q.reshape(8, 64))))
    assert np.array_equal(model.average(frames, 3), model.measure(i, q, 3, 64))


def test_vectors_are_what_the_model_computes(tmp_path):
    i, q = model.simulate([(1300.0, 0.3)], 4 * 64, seed=5)
    folder = model.write_vectors(tmp_path / "v", i, q, 2, 64)
    si, sq = np.loadtxt(folder / "samples.txt", dtype=np.int64).T
    got = np.array([int(x) for x in (folder / "power.txt").read_text().split()], dtype=np.uint64)
    assert np.array_equal(got, model.measure(si, sq, 2, 64))
    re, im = np.loadtxt(folder / "fft.txt", dtype=np.int64).T
    assert np.array_equal(model.power(re, im), model.power(*model.fft_fixed(*model.apply_window(si[:64], sq[:64]))))


def test_same_dbfs_as_the_101_labs():
    """A tone on a bin of both instruments reads the same in first-capture and here."""
    sys.path.insert(0, str(acceptance.LABS_101 / "first-capture"))
    import first_capture as fc
    rf = 1228.8 + 0.6 * 100                          # on a bin of 75 kHz and of 600 kHz
    _, lab, _ = fc.peak(fc.simulate(rf, amp=0.25))
    i, q = model.simulate([(rf, 0.25)], 4096 * 4)
    _, here = model.spectrum(model.measure(i, q, 2)).peak()
    assert here == pytest.approx(lab, abs=0.05) and here == pytest.approx(-12.04, abs=0.05)


# ----------------------------------------------------------------- registers and driver
def test_c_header_matches_python():
    text = (CAP / "sw" / "spectrum_regs.h").read_text(encoding="utf-8")
    c = {}
    for name, value in re.findall(r"#define (SPEC_\w+)\s+(\(?[^/\n]+)", text):
        c[name] = eval(re.sub(r"(?<=[0-9A-Fa-f])u\b", "", value.strip()))
    want = {"SPEC_REG_ID": regs.ID, "SPEC_REG_CTRL": regs.CTRL, "SPEC_REG_AVG_LOG2": regs.AVG_LOG2,
            "SPEC_REG_STATUS": regs.STATUS, "SPEC_REG_FRAMES": regs.FRAMES, "SPEC_REG_PEAK_BIN": regs.PEAK_BIN,
            "SPEC_REG_POWER": regs.POWER, "SPEC_ID_VALUE": regs.ID_VALUE, "SPEC_CTRL_START": regs.CTRL_START,
            "SPEC_CTRL_RESET": regs.CTRL_RESET, "SPEC_STATUS_BUSY": regs.STATUS_BUSY,
            "SPEC_STATUS_DONE": regs.STATUS_DONE, "SPEC_STATUS_OVERFLOW": regs.STATUS_OVERFLOW,
            "SPEC_STATUS_GAP": regs.STATUS_GAP, "SPEC_NFFT": regs.NFFT, "SPEC_AVG_LOG2_MAX": regs.AVG_LOG2_MAX,
            "SPEC_POWER_FRAC": regs.POWER_FRAC}
    assert c == want
    assert regs.POWER_FRAC == model.AVG_FRAC and regs.NFFT == model.NFFT


class FakeCore:
    """Answers like the registers, without the hardware."""

    def __init__(self, power, status_after=3):
        self.words = regs.power_to_words(power)
        self.polls, self.status_after, self.k = 0, status_after, None

    def read(self, a):
        if a == regs.ID:
            return regs.ID_VALUE
        if a == regs.STATUS:
            self.polls += 1
            return regs.STATUS_DONE if self.polls >= self.status_after else regs.STATUS_BUSY
        if a == regs.FRAMES:
            return 0
        return int(self.words[(a - regs.POWER) // 4])

    def write(self, a, v):
        if a == regs.AVG_LOG2:
            self.k = v
        if a == regs.CTRL:
            self.polls = 0


def test_driver():
    rng = np.random.default_rng(3)
    power = rng.integers(0, 2**63, 4096, dtype=np.uint64)
    core = FakeCore(power)
    assert np.array_equal(regs.Spectrum(core).measure(5), power) and core.k == 5
    runs, seconds, status = regs.Spectrum(core).soak(0.02)
    assert runs >= 1 and seconds >= 0.02 and status in (regs.STATUS_DONE, regs.STATUS_BUSY)
    with pytest.raises(TimeoutError, match="FRAMES stuck at 0"):
        regs.Spectrum(FakeCore(power, status_after=10**9)).measure(0, timeout_s=0.01)
    with pytest.raises(ValueError):
        regs.Spectrum(core).start(17)

    class Dead:
        read = staticmethod(lambda a: 0)
    with pytest.raises(RuntimeError, match="wrong address"):
        regs.Spectrum(Dead())


# ------------------------------------------------------------------------ acceptance
def failed(cap) -> set[int]:
    return {v.number for v in acceptance.judge(cap) if v.passed is False}


def test_the_model_passes_all_six(tmp_path):
    folder = acceptance.simulate().save(tmp_path / "good")
    assert (folder / "tone.u64").stat().st_size == 32768
    verdicts = acceptance.judge(acceptance.Capture.load(folder))
    assert [v.passed for v in verdicts] == [True] * 6, "\n".join(map(str, verdicts))


@pytest.mark.parametrize("fault,tests", [
    ("iq-swapped", {2, 3}), ("bit-reversed", {2, 3}), ("no-window", {2}), ("sum-not-mean", {2, 4}),
    ("same-frame", {4, 5}), ("words-swapped", {2, 3}), ("gaps", {6}),
])
def test_each_fault_is_caught(fault, tests):
    assert failed(acceptance.simulate(fault)) == tests


def test_an_unnamed_line_fails_the_floor_and_a_named_one_does_not():
    cap = acceptance.simulate()
    k = model.mhz_to_bin(1250.0)
    cap.power["floor_256"][k] *= 10                  # a line 10 dB above the floor
    assert failed(cap) == {5}
    cap.info["floor"]["known_spurs_mhz"] = [1250.0]
    assert failed(cap) == set()


def test_a_tilted_floor_fails():
    cap = acceptance.simulate()
    tilt = 10 ** (np.linspace(0, 5, 4096) / 10)      # 5 dB across the span, 4 across the passband
    for name in ("floor_1", "floor_256"):
        cap.power[name] = np.fft.ifftshift(np.fft.fftshift(cap.power[name]) * tilt).astype(np.uint64)
    assert failed(cap) == {5}


def test_short_soak_missing_data_and_wrong_id():
    cap = acceptance.simulate()
    cap.info["soak"]["seconds"] = 12
    cap.identity(0)
    del cap.power["two_tones"]
    got = {v.number: v.passed for v in acceptance.judge(cap)}
    assert got == {1: False, 2: True, 3: None, 4: True, 5: True, 6: False}


def test_command_line(tmp_path, capsys):
    assert acceptance.main(["--simulate", str(tmp_path / "a")]) == 0
    assert "6 of 6 passed" in capsys.readouterr().out
    assert acceptance.main([str(tmp_path / "a")]) == 0
    assert acceptance.main(["--simulate", str(tmp_path / "b"), "--fault", "gaps"]) == 1
    assert acceptance.main([str(tmp_path / "nothing")]) == 2
    assert model.main(["--avg-log2", "2"]) == 0
    assert "peak bin 949: 1299.975 MHz" in capsys.readouterr().out
