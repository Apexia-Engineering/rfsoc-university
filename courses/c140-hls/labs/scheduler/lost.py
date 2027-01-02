#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Watch a compiler throw a loop away. g++ does to this loop what HLS does to it.

    python3 lost.py

Two versions of the energy loop go through g++ -O2. One returns the sum. The other works it
out and forgets to return it. The script counts the multiplications in the machine code.
"""
from __future__ import annotations

import os
import re
import subprocess

CODE = """
int kept(const short i[1024], const short q[1024]) {
  int sum = 0;
  for (int n = 0; n < 1024; n++) sum += i[n] * i[n] + q[n] * q[n];
  return sum;
}
void lost(const short i[1024], const short q[1024]) {
  int sum = 0;
  for (int n = 0; n < 1024; n++) sum += i[n] * i[n] + q[n] * q[n];
}
"""


def instructions() -> dict[str, list[str]]:
    """The machine instructions of each function, without labels and directives."""
    asm = subprocess.run([os.environ.get("CXX", "g++"), "-O2", "-fno-tree-vectorize", "-S", "-o", "-", "-x", "c++", "-"],
                         input=CODE, capture_output=True, text=True, check=True).stdout
    out: dict[str, list[str]] = {}
    for name in ("kept", "lost"):
        body = re.search(rf"^_?_Z\d+{name}PKsS0_:(.*?)^\s*\.cfi_endproc", asm, re.S | re.M).group(1)
        out[name] = [line.split("#")[0].strip() for line in body.splitlines() if re.match(r"\s+[a-z]", line)]
    return out


def main() -> None:
    for name, code in instructions().items():
        mul = sum(bool(re.match(r"(i?mul|madd|smull|smaddl)", line)) for line in code)
        print(f"{name}: {len(code)} instructions, {mul} of them multiply")
        if len(code) < 4:
            print("      " + "; ".join(code))


if __name__ == "__main__":
    main()
