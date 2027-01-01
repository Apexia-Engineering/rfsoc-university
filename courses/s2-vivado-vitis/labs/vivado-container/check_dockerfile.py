# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Catch the expensive and the forbidden mistakes in a Dockerfile for licensed tools.

    python3 check_dockerfile.py Dockerfile

It looks for a license baked into the image, an installer copied into a layer, and a base image
that can change under you. It is a reader, not a Docker replacement: `docker build` still decides.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def instructions(text: str) -> list[tuple[str, str]]:
    """Dockerfile instructions with comments removed and continued lines joined."""
    kept = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    out = []
    for ln in re.sub(r"\\\s*\n", " ", kept).splitlines():
        word, _, rest = ln.strip().partition(" ")
        if word:
            out.append((word.upper(), rest.strip()))
    return out


def problems(text: str) -> list[str]:
    out = []
    for word, rest in instructions(text):
        if word in ("ENV", "ARG") and re.search(r"(XILINXD|LM)_LICENSE_FILE\s*[= ]\s*\S", rest):
            out.append(f"{word} sets a license: pass it with `docker run -e` instead, so it is not stored in the image")
        if word in ("COPY", "ADD") and re.search(r"\.lic\b", rest):
            out.append(f"{word} puts a license file in a layer. Deleting it later does not remove it")
        if word in ("COPY", "ADD") and re.search(r"\.(tar|tgz|tar\.gz|bin|exe)\b|INSTALLER", rest):
            out.append(f"{word} puts the installer in a layer. A later rm hides it, and the image keeps its full size")
        if word == "FROM" and not re.search(r":[\w.-]*\d", rest.split(" ")[0]) and "@sha256:" not in rest:
            out.append(f"FROM {rest} has no fixed version, so next month's build starts from something else")
    return out


def main() -> int:
    found = problems(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for p in found:
        print(f"PROBLEM: {p}")
    print(f"{len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
