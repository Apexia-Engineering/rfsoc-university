# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""make report: your count by hand, then Yosys's count, for the four designs in rtl/count_me."""
from pathlib import Path

import f7lab

LAB = Path(__file__).resolve().parent


def by_hand(top: str, w: int) -> dict:
    """The rules from the lesson. CARRY8 is counted in whole blocks of eight bits."""
    up = lambda a, b: -(-a // b)
    return {
        "add_reg": {"lut": w, "ff": w, "carry8": up(w, 8)},
        "mux16_reg": {"lut": 4 * w, "ff": w, "carry8": 0},
        "equal_reg": {"lut": up(w, 3) + up(up(w, 3), 6), "ff": 1, "carry8": 0},
        "count_reg": {"lut": 1, "ff": w, "carry8": up(w, 8)},
    }[top]


DESIGNS = [("add_reg", 32), ("mux16_reg", 8), ("equal_reg", 32), ("count_reg", 32)]

if __name__ == "__main__":
    hdl = f7lab.languages()[0]
    print(f"{'design':<14}{'by hand':>26}{'Yosys':>26}")
    print(f"{'':<14}{'LUT    FF  CARRY8':>26}{'LUT    FF  CARRY8':>26}")
    for top, w in DESIGNS:
        h, y = by_hand(top, w), f7lab.resources(LAB, hdl, ["count_me"], top, {"WIDTH": w})
        row = lambda d: f"{d['lut']:>11}{d['ff']:>6}{d['carry8']:>8}"
        print(f"{top + ' ' + str(w):<14} {row(h)} {row(y)}")
