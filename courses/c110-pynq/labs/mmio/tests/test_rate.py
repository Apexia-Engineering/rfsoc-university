# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rate  # noqa: E402


def test_measure_and_table():
    mmio, _ = rate.plain_mmio()
    rows = rate.measure(mmio, 0, 1024, batches=3)
    assert all(t > 0 for t in rows.values())
    assert rows["mmio.array[0:1024]"] < rows["mmio.read()"]  # one Python call for 1024 words beats one each
    text = rate.table({"x": 10e-6})
    assert "0.40 MB/s" in text and "40.960 ms" in text and "9830.4 MB/s" in text
