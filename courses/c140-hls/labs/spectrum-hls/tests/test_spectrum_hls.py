# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 12: the HLS kernel against the capstone's golden model, driver and acceptance tests."""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import csim  # noqa: E402
import hls_map  # noqa: E402
import hlslab  # noqa: E402

acceptance, model, regs = csim.acceptance, csim.model, csim.regs
RNG = np.random.default_rng(1224)


def analyzer(i: np.ndarray, q: np.ndarray) -> regs.Spectrum:
    """The instrument on fixed samples. The stale ones in front are a full-scale square wave, which
    must leave no trace."""
    def source(count: int):
        stale = np.where(np.arange(csim.STALE) % 2, 32767, -32768)
        assert count == csim.STALE + len(i)
        return np.concatenate([stale, i]), np.concatenate([stale, q])
    return regs.Spectrum(hls_map.CapstoneMap(csim.CsimIp(source)))


@pytest.mark.parametrize("avg_log2, kind", [(0, "noise"), (1, "noise"), (0, "corner"), (0, "silence"), (0, "tie"), (2, "tones")])
def test_bit_for_bit(avg_log2: int, kind: str) -> None:
    n = 4096 << avg_log2
    i, q = {"noise": lambda: RNG.integers(-2**15, 2**15, (2, n)),
            "corner": lambda: (np.full(n, 2**15 - 1), np.full(n, -2**15)),
            "silence": lambda: np.zeros((2, n), np.int64),
            # A real signal: bins 3 and 4093 are equal, and 4093 arrives first. PEAK_BIN must say 3.
            "tie": lambda: (np.round(2**14 * np.cos(2 * np.pi * 3 * np.arange(n) / n)).astype(np.int64), np.zeros(n, np.int64)),
            "tones": lambda: model.simulate([(1300.0, 0.5), (1120.0, 0.001)], n)}[kind]()
    spec = analyzer(i, q)
    got, want = spec.measure(avg_log2), model.measure(i, q, avg_log2)
    assert np.array_equal(got, want)
    assert spec.bus.read(regs.PEAK_BIN) == model.peak_bin(want)
    assert spec.bus.read(regs.FRAMES) == 1 << avg_log2


def test_registers() -> None:
    i, q = np.full(4096, 100), np.full(4096, 32764)                   # Q touches the end of its range
    spec = analyzer(i, q)
    assert spec.bus.read(regs.ID) == regs.ID_VALUE
    assert spec.status() == 0
    spec.measure(0)
    assert spec.status() == regs.STATUS_DONE | regs.STATUS_OVERFLOW
    spec.bus.mmio.source = lambda count: np.zeros((2, count), np.int64)  # a quiet run does not clear the flag
    spec.measure(0)
    assert spec.status() == regs.STATUS_DONE | regs.STATUS_OVERFLOW
    spec.bus.mmio.source = None                                       # and clearing it takes no samples
    spec.reset()
    assert spec.status() == 0 and spec.bus.read(regs.FRAMES) == 0
    spec.bus.write(regs.AVG_LOG2, 31)
    assert spec.bus.read(regs.AVG_LOG2) == 16


@pytest.mark.parametrize("value, clipped", [(32764, True), (32763, False), (-32765, True), (-32764, False)])
def test_both_ends_of_the_range(value: int, clipped: bool) -> None:
    """The converter's 14 bits sit at the top of the word, so the last two bits do not count."""
    i = np.zeros(4096, np.int64)
    i[1000] = value
    spec = analyzer(i, 0 * i)
    spec.measure(0)
    assert bool(spec.status() & regs.STATUS_OVERFLOW) == clipped


@functools.lru_cache(maxsize=None)
def door_bench():
    return hlslab.build(__file__, ["tb_take.cpp"])


def front_door(*args: int) -> list[int]:
    return [int(v) for v in door_bench()(*args).stdout.split()]


@pytest.mark.parametrize("wait, gap_at, gap, rail_at, overflow, missed", [
    (0, -1, 0, -1, 0, 0),
    (500, -1, 0, -1, 0, 0),                                 # silence before the first sample is not a gap
    (0, 0, 2, -1, 0, 0),                                    # nor between the last stale sample and the first real one
    (0, 1, 1, -1, 0, 1),                                    # one clock without a sample, near the start
    (0, 8191, 3, -1, 0, 1),                                 # and before the last sample
    (0, -1, 0, 8191, 1, 0),                                 # the last sample at full scale
])
def test_front_door(wait, gap_at, gap, rail_at, overflow, missed) -> None:
    seen_overflow, seen_gap, first, _, count, wrong = front_door(wait, gap_at, gap, rail_at)
    assert (seen_overflow, seen_gap) == (overflow, missed)
    assert (first, count, wrong) == (1, 8192, 0)


def test_acceptance() -> None:
    """Five of the six pass in C simulation. The sixth is about time, so it must be missing, not passed."""
    passed = [v.passed for v in acceptance.judge(csim.capture())]
    assert passed == [True] * 5 + [None]


def test_vitis_test_bench(tmp_path: Path) -> None:
    i, q = model.simulate([(1300.0, 0.25)], 8192)
    model.write_vectors(tmp_path, i, q, 1)
    done = hlslab.build(__file__, ["spectrum_hls.cpp", "tb_spectrum_hls.cpp"])(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_vitis_settings_name_files_that_exist() -> None:
    """For this lab and for the four it grew out of. Files in build/ are made by `make vectors`."""
    for name in ("tuner-kernels", "fft-stream", "channelizer", "wide-stream", "spectrum-hls"):
        cfg = LAB.parent / name / "hls_config.cfg"
        keys = [line.split("=", 1) for line in cfg.read_text().splitlines() if "=" in line and not line.startswith("#")]
        for key, value in keys:
            if key in ("syn.file", "tb.file") and not value.startswith("build/"):
                assert (cfg.parent / value).is_file(), f"{cfg.parent.name}/{cfg.name}: {value}"
        top = dict(keys)["syn.top"]
        assert any(f"void {top}(" in (cfg.parent / v).read_text() for k, v in keys if k == "syn.file"), f"{cfg}: no function {top}"
