# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The three decisions that make a testbench worth running.

Your turn. This testbench passes on the good filter. It also passes on four
broken ones. Run `make test` to see which, and improve these three things until
it catches them all:

  PARTS   which parts of the frozen input to send. The names and what each one is
          for are in ../golden-model/vectors/manifest.json
  beats   when to send them. None in the list means a clock with valid low
  check   how to compare. Ask what happens if nothing comes out
"""
from __future__ import annotations

import random

PARTS = ["tone"]                                          # TODO


def beats(x: list[int], rng: random.Random) -> list[int | None]:
    """The samples with empty clocks (None) between some of them."""
    return list(x)                                        # TODO


def check(got: list[int], want: list[int]) -> None:
    """Compare the outputs that arrived with the golden ones."""
    for n, (g, w) in enumerate(zip(got, want)):           # TODO
        assert g == w, f"output {n}: got {g}, want {w}"
