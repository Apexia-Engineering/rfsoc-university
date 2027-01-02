# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every fault is caught by the check that should catch it, and good captures pass."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import health as h  # noqa: E402

CAUGHT_BY = {
    "dead-input": {"alive"},
    "stuck-q": {"alive", "I and Q"},
    "q-is-i": {"I and Q"},
    "bytes-swapped": {"wrapping", "clipping"},         # the level is one no ADC can give
    "unsigned": {"wrapping", "clipping", "continuity", "lanes"},   # one cause, four symptoms
    "shifted-right": {"alignment"},
    "lanes-reversed": {"lanes"},
    "lane-late": {"lanes"},
    "gap": {"continuity"},
    "held": {"repeats", "lanes"},
    "clipped": {"clipping", "wrapping"},
    "adc-clipped": {"clipping"},                       # no code comes near the rails: only the level tells
}


def failing(x):
    return {f.check for f in h.check(x) if f.ok is False}


def test_every_fault_is_listed():
    assert set(CAUGHT_BY) | {"none"} == set(h.FAULTS)


@pytest.mark.parametrize("name", CAUGHT_BY)
def test_fault_is_caught(name):
    assert failing(h.FAULTS[name][1](h.good())) == CAUGHT_BY[name]


def test_good_captures_pass():
    for seed in range(12):
        for offset in (71.2, -100.3, 13.7):
            assert not failing(h.good(seed=seed, offset_mhz=offset)), (seed, offset)
    assert not failing(h.good(amp=0.49))


def test_a_level_no_real_tone_can_have():
    """An ADC at full scale is 0.5 in I/Q. Above that the ADC has clipped, although I and Q look free."""
    assert failing(h.good(amp=0.56)) == {"clipping"}
    codes = h.FAULTS["adc-clipped"][1](h.good())
    assert abs(codes).max() < 0.64 * 32768, "a clipped ADC stays far away from the rails in I/Q"


def test_noise_alone_is_not_condemned():
    rng = np.random.default_rng(1)
    x = 1e-2 * (rng.standard_normal(4096) + 1j * rng.standard_normal(4096))
    found = {f.check: f.ok for f in h.check(x)}
    assert False not in found.values()
    assert found["lanes"] is None and found["continuity"] is None, "without a tone it must say that it cannot tell"


def test_command_line(tmp_path, capsys):
    np.save(tmp_path / "x.npy", h.good() / 32768 @ np.array([1, 1j]))
    assert h.main([str(tmp_path / "x.npy")]) == 0
    assert h.main(["--demo", "gap"]) == 1
    assert "sample 2000" in capsys.readouterr().out
