# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Walk a level through a chain, and judge what each part sees. Complete the four functions.

    python3 work/chain.py            the six designs, side by side
    python3 work/chain.py B          one design, stage by stage, at +30 dBm
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts  # noqa: E402


def noise_figure_db(stages):
    """Friis' formula. Work in ratios, and divide each stage's own noise by all the gain before it."""
    return None  # your code


def input_levels(stages, pin_dbm):
    """The level at the input of every stage, in order, for this level at the antenna."""
    return None  # your code: s.out(level) gives a stage's output, saturation and limiting included


def margins(stages, pin_dbm):
    """How far below its own absolute maximum each input stays. Negative means damage."""
    return None  # your code


def full_scale_at_antenna(stages):
    """The small-signal antenna level, in dBm, that just fills the converter."""
    return None  # your code: the last stage is the converter itself


def table(accident=30.0):
    print(f"{'design':26s}{'NF':>7s}{'full scale':>12s}{'LNA sees':>10s}{'ADC sees':>10s}{'worst margin':>14s}")
    for name, st in parts.DESIGNS.items():
        lv, mg = input_levels(st, accident), margins(st, accident)
        lna = max(p for s, p in zip(st, lv) if s.name == "LNA")
        worst = min(mg)
        print(f"{name:26s}{noise_figure_db(st):5.1f} dB{full_scale_at_antenna(st):8.1f} dBm{lna:+7.1f}   {lv[-1]:+7.1f}   "
              f"{worst:+8.1f} dB  {'ok' if worst >= 3 else 'thin' if worst >= 0 else 'DAMAGE: ' + st[mg.index(worst)].name}")


def one(letter, accident=30.0):
    name, st = next((k, v) for k, v in parts.DESIGNS.items() if k.startswith(letter.upper()))
    print(f"{name}: {accident:+.0f} dBm at the antenna")
    for s, p, m in zip(st, input_levels(st, accident), margins(st, accident)):
        print(f"  {s.name:10s} sees {p:+6.1f} dBm   " + ("no limit given" if m == parts.INF else f"limit {s.max_in_dbm:+.1f}, margin {m:+.1f} dB"))


if __name__ == "__main__":
    one(sys.argv[1]) if len(sys.argv) > 1 else table()
