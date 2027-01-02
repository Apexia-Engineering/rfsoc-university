#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Four vendors, four support lists: which combinations of versions are on all of them?

    python3 matrix.py                                   every CASPER branch for the RFSoC 4x2
    python3 matrix.py 2023.1 R2022a --ubuntu 22.04.4    one combination of your own

CASPER says what it has built with. AMD and MathWorks say what they support. This script puts the
lists side by side and takes the overlap, which is how to settle any "will it work with" question.
The lists were read from the documents named below; check them again before you buy or install.
"""
from __future__ import annotations

import argparse
import sys


def points(major: str, first: int, last: int) -> list[str]:
    """Ubuntu point releases: points('20.04', 0, 2) is 20.04, 20.04.1, 20.04.2."""
    return [major if n == 0 else f"{major}.{n}" for n in range(first, last + 1)]


# AMD UG973, "Supported Operating Systems", the edition for each release (Ubuntu only)
VIVADO = {
    "2021.1": points("16.04", 5, 6) + points("18.04", 1, 4) + points("20.04", 0, 1),
    "2021.2": points("16.04", 5, 6) + points("18.04", 1, 5) + points("20.04", 0, 2),
    "2023.1": points("18.04", 1, 6) + points("20.04", 0, 5) + points("22.04", 0, 1),
    "2025.1": points("22.04", 2, 5) + points("24.04", 0, 1),
}
# AMD UG1483, "Supported MATLAB Versions and Operating Systems": (Ubuntu, MATLAB)
COMPOSER = {
    "2021.1": (points("16.04", 5, 6) + points("18.04", 1, 5), ["R2020a", "R2020b", "R2021a"]),
    "2021.2": (points("18.04", 4, 5) + points("20.04", 0, 0), ["R2020a", "R2020b", "R2021a"]),
    "2023.1": (points("18.04", 4, 6) + points("20.04", 0, 5), ["R2021a", "R2021b", "R2022a"]),
    "2025.1": (points("22.04", 2, 5) + points("24.04", 0, 1), ["R2024a", "R2024b"]),
}
# MathWorks system requirements for Linux (major releases), and Python versions by release
MATLAB = {
    "R2021a": (["16.04", "18.04", "20.04"], ["2.7", "3.7", "3.8"]),
    "R2022a": (["18.04", "20.04"], ["2.7", "3.8", "3.9"]),
    "R2025a": (["20.04", "22.04", "24.04"], ["3.9", "3.10", "3.11", "3.12"]),
}
# CASPER: branch, Vivado, MATLAB, the Ubuntu and Python it was tested on, and where that is written
CASPER = [
    ("m2021a", "2021.1", "R2021a", "20.04", "3.8", "published matrix"),
    ("m2022a", "2023.1", "R2022a", "20.04", "3.8", "published matrix"),
    ("m2025a", "2025.1", "R2025a", None, None, "the branch's example file only"),
]


def overlap(vivado: str, matlab: str) -> list[str]:
    """Ubuntu releases that Vivado, Model Composer and MATLAB all list."""
    return [u for u in VIVADO[vivado] if u in COMPOSER[vivado][0] and u[:5] in MATLAB[matlab][0]]


def problems(vivado: str, matlab: str, ubuntu: str | None = None, python: str | None = None) -> list[str]:
    """What the vendors' lists have against a combination. An empty list means nothing."""
    out = []
    if matlab not in COMPOSER[vivado][1]:
        out.append(f"AMD lists {' and '.join(COMPOSER[vivado][1])} for Model Composer {vivado}, not {matlab}")
    if ubuntu:
        exact = "." in ubuntu[5:]                         # 20.04.3 is one release, 20.04 is the whole family
        for who, listed in (("Vivado", VIVADO[vivado]), ("Model Composer", COMPOSER[vivado][0])):
            if not any(u == ubuntu if exact else u[:5] == ubuntu for u in listed):
                out.append(f"AMD does not list Ubuntu {ubuntu} for {who} {vivado}")
        if ubuntu[:5] not in MATLAB[matlab][0]:
            out.append(f"MathWorks does not list Ubuntu {ubuntu[:5]} for {matlab}")
    if python and python not in MATLAB[matlab][1]:
        out.append(f"MathWorks does not list Python {python} for {matlab}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vivado", nargs="?", choices=sorted(VIVADO))
    ap.add_argument("matlab", nargs="?", choices=sorted(MATLAB))
    ap.add_argument("--ubuntu", help="such as 20.04 or 20.04.5")
    ap.add_argument("--python", help="such as 3.8")
    args = ap.parse_args()
    if args.vivado and not args.matlab:
        ap.error("give a MATLAB release too")
    rows = [(None, args.vivado, args.matlab, args.ubuntu, args.python, "")] if args.vivado else CASPER
    for branch, vivado, matlab, ubuntu, python, source in rows:
        if branch:
            print(f"{branch}: Vivado and Model Composer {vivado}, {matlab}" + (f", Ubuntu {ubuntu}, Python {python}" if ubuntu else "") + f" ({source})")
        both = overlap(vivado, matlab)
        print(f"  on all three Ubuntu lists: {', '.join(both) or 'nothing'}")
        for p in problems(vivado, matlab, ubuntu, python) or ["no objections"]:
            print(f"  {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
