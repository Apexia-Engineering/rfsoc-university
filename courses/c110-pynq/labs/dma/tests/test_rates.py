# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rates  # noqa: E402


def test_ports_and_streams():
    assert rates.port_mbs() == pytest.approx(5328) and rates.port_mbs(mhz=310) == pytest.approx(4960)
    assert rates.stream_mbs(2457.6) == pytest.approx(9830.4) and rates.stream_mbs(307.2) == pytest.approx(1228.8)
    assert rates.stream_mbs(2457.6) > rates.port_mbs()  # one full-rate channel does not fit in one port


def test_overhead_eats_small_transfers():
    size = rates.half_rate_bytes(4960, 100)
    assert size == pytest.approx(496_000)
    assert rates.effective_mbs(size, 4960, 100) == pytest.approx(2480)
    assert rates.effective_mbs(4096, 4960, 100) == pytest.approx(40.6, abs=0.1)


def test_judge():
    assert "impossible" in rates.judge(65536, 5e-6) and "%" in rates.judge(65536, 120e-6)
