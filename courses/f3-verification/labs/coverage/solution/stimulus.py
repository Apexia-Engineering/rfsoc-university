# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What to send to cmult, and what counts as having sent enough (reference answer)."""
from itertools import combinations

from fcov import Coverage, Cross, Point

LOW, HIGH = -32768, 32767


def pick(rng):
    """One input. Half the time a value where something can go wrong, half the time anything."""
    if rng.random() < 0.5:
        return rng.choice([LOW, 0, HIGH])
    return rng.randint(LOW, HIGH)


def kind(v):
    """The five kinds of input that the specification treats differently, or that hardware might."""
    return "low" if v == LOW else "high" if v == HIGH else "zero" if v == 0 else "neg" if v < 0 else "pos"


def clip_kind(v):
    return "high" if v == HIGH else "low" if v == LOW else "inside"


def make_coverage():
    """Every combination of kinds at the inputs, and every clip at the outputs."""
    inputs = [Point(name, kind, ["low", "neg", "zero", "pos", "high"]) for name in ("ar", "ai", "br", "bi")]
    outputs = [Point(name, clip_kind, ["low", "inside", "high"]) for name in ("pr", "pi")]
    pairs = [Cross(*two) for two in combinations(inputs, 2)]
    return Coverage(*inputs, *outputs, *pairs, Cross(*inputs))
