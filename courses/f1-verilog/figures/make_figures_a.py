#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Data for the plots in F1 modules 1 to 6.

    python make_figures_a.py            write the JSON files next to this script
    python make_figures_a.py --check    also run labs/signed-math/rtl/gain.sv in Icarus and
                                        confirm that the model of the broken gain matches it

Everything here is computed, not measured: a sine through the correct gain block of the
signed-math lab and through its unfinished starter.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / "labs" / "signed-math"
sys.path.insert(0, str(LAB))
from gain_model import gain  # noqa: E402

N = 128  # samples in the plots: two periods of 64


def sine(amplitude: int) -> np.ndarray:
    return np.round(amplitude * np.sin(2 * np.pi * np.arange(N) / 64)).astype(np.int64)


def starter_gain(x: np.ndarray, g: int) -> np.ndarray:
    """rtl/gain.sv as handed out: g is unsigned, so x is read as unsigned too, and the top bits are cut."""
    product = (x & 0xFFFF) * (g & 0xFFFF) & 0xFFFFFFFF
    y = product >> 14 & 0xFFFF
    return np.where(y >= 32768, y - 65536, y)


def signed_gain_without_hold(x: np.ndarray, g: int) -> np.ndarray:
    """The starter with its sign repaired, and still no saturation."""
    y = (x * g >> 14) & 0xFFFF
    return np.where(y >= 32768, y - 65536, y)


def write(name: str, data: dict) -> None:
    (HERE / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}.json")


def figures() -> None:
    x = sine(12000)
    write(
        "gain-sign",
        {
            "settings": "SIMULATED · x AMPLITUDE 12000 · GAIN 0.5 (g = 8192)",
            "x": {"label": "Sample", "min": 0, "max": N - 1},
            "y": {"label": "y (16-bit signed)", "min": -34000, "max": 34000},
            "series": [
                {"name": "expected", "x0": 0, "dx": 1, "y": gain(x, 8192).tolist(), "dash": True},
                {"name": "from the block", "x0": 0, "dx": 1, "y": starter_gain(x, 8192).tolist()},
            ],
            "lines": [{"y": 32767, "label": "32767"}, {"y": -32768, "label": "−32768"}],
        },
    )
    x = sine(26000)
    write(
        "gain-wrap",
        {
            "settings": "SIMULATED · x AMPLITUDE 26000 · GAIN 1.5 (g = 24576)",
            "x": {"label": "Sample", "min": 0, "max": N - 1},
            "y": {"label": "y (16-bit signed)", "min": -34000, "max": 34000},
            "series": [{"name": "y", "x0": 0, "dx": 1, "y": signed_gain_without_hold(x, 24576).tolist()}],
            "lines": [{"y": 32767, "label": "32767"}, {"y": -32768, "label": "−32768"}],
        },
    )
    write(
        "gain-hold",
        {
            "settings": "SIMULATED · x AMPLITUDE 26000 · GAIN 1.5 (g = 24576)",
            "x": {"label": "Sample", "min": 0, "max": N - 1},
            "y": {"label": "y (16-bit signed)", "min": -34000, "max": 34000},
            "series": [{"name": "y", "x0": 0, "dx": 1, "y": gain(x, 24576).tolist()}],
            "lines": [{"y": 32767, "label": "32767"}, {"y": -32768, "label": "−32768"}],
        },
    )


def check() -> None:
    """Run the real starter on both sines and a few gains, and compare with the model."""
    rows = [(int(v), g) for a, g in ((12000, 8192), (26000, 24576), (12000, 16384)) for v in sine(a)]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "tb.sv").write_text(
            "module tb; logic clk=0; logic signed [15:0] x, y; logic [15:0] g; gain d(.clk(clk),.x(x),.g(g),.y(y));\n"
            "initial begin\n"
            + "".join(f"x={v & 0xFFFF}; g={g}; #1 clk=1; #1 $display(\"%0d\", y); clk=0;\n" for v, g in rows)
            + "$finish; end endmodule\n"
        )
        subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", "sim", "tb.sv", str(LAB / "rtl" / "gain.sv")], cwd=t, check=True)
        out = subprocess.run(["vvp", "-n", "sim"], cwd=t, check=True, capture_output=True, text=True).stdout
    got = [int(line) for line in out.split() if line.lstrip("-").isdigit()]
    want = [int(starter_gain(np.array([v]), g)[0]) for v, g in rows]
    assert got[: len(want)] == want, "the model of the starter and rtl/gain.sv disagree"
    print(f"check: the model matches rtl/gain.sv on {len(want)} samples")


if __name__ == "__main__":
    figures()
    if "--check" in sys.argv:
        check()
