# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 6: every version of the filter gives the same outputs; only the clocks differ."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
from designs import DESIGNS  # noqa: E402

# What each architecture should take: (latency in clocks, clocks per output sample).
EXPECTED = {"fir_serial": (36, 31.0), "fir_direct": (2, 1.0), "fir_pipe": (8, 1.0), "fir_sym": (8, 1.0), "fir_par4": (8, 0.25)}


def simulate(name: str, hdl: str = "sv") -> dict:
    sources, lanes, samples = DESIGNS[name]
    if hdl == "vhdl":
        sources = [s.replace(".sv", ".vhd") for s in sources]
    out = LAB / "build" / f"{name}-{hdl}.json"
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    env = {"LANES": str(lanes), "SAMPLES": str(samples if hdl == "sv" else 400), "RESULT": str(out)}
    f8lab.run(LAB, hdl, name, sources, "bench_par", extra_env=env)
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize("hdl", f8lab.hdls())
def test_your_four_lanes(hdl):
    r = simulate("fir_par4", hdl)
    assert (r["latency"], r["clocks_per_output"]) == EXPECTED["fir_par4"]


@pytest.mark.parametrize("name", [n for n in DESIGNS if n != "fir_par4"])
def test_given_versions(name):
    r = simulate(name)
    assert (r["latency"], r["clocks_per_output"]) == EXPECTED[name]
