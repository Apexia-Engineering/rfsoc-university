#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the figures of S3. Nothing here is random.   python3 make_figures.py

uart-wrong-baud.json   one letter on the serial line, and where two receivers sample it
boot-times.json        when each kernel line was printed, from the captured log in labs/boot-log
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / "labs/boot-log"
sys.path.insert(0, str(LAB))
import baud  # noqa: E402


def save(name, fig):
    (HERE / f"{name}.json").write_text(json.dumps(fig, separators=(",", ":")) + "\n")


def uart():
    data, bit_us = b"A", 1e6 / 115200
    xs = [round(i / 10 * bit_us, 3) for i in range(-10, 121)]          # the line, ten points a bit
    ys = [baud.line_level(data, i / 10) for i in range(-10, 121)]
    series = [{"name": "the line", "x": xs, "y": ys, "style": "step"}]
    for name, rx, level in (("sampled at 115200", 115200, 1.25), ("sampled at 230400", 230400, -0.25)):
        t = [(k + 0.5) * 115200 / rx for k in range(10)]
        series.append({"name": name, "x": [round(v * bit_us, 2) for v in t], "y": [level] * 10, "style": "points"})
        print(name, "first byte", hex(baud.receive(data, 115200, rx)[0][0]))
    return {"settings": "LETTER A · 115200 BAUD 8N1 · SIMULATED",
            "x": {"label": "Time (µs)", "min": -10, "max": 105}, "y": {"label": "Line level", "min": -0.6, "max": 1.6},
            "series": series}


def boot_times():
    series = []
    for name, label in (("good", "console works"), ("no-root", "no root file system")):
        t = [float(m.group(1)) for ln in (LAB / f"logs/{name}.txt").read_text().splitlines()
             if (m := re.match(r"\[\s*(\d+\.\d+)\]", ln))]
        series.append({"name": label, "x": [round(v, 3) for v in t], "y": list(range(1, len(t) + 1)), "style": "step"})
        gaps = sorted(((b - a, a) for a, b in zip(t, t[1:])), reverse=True)[:3]
        print(name, len(t), "lines; longest silences:", [(round(g, 1), round(at, 1)) for g, at in gaps])
    return {"settings": "QEMU XLNX-ZCU102 · KERNEL LOG · SIMULATED BOARD",
            "x": {"label": "Kernel time (s)", "min": 0}, "y": {"label": "Lines printed", "min": 0}, "series": series}


if __name__ == "__main__":
    save("uart-wrong-baud", uart())
    save("boot-times", boot_times())
