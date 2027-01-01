#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Goodput of a 100 Gb/s link against packet size, from your ethernet.py."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / os.environ.get("F7_SRC", "work")))

import ethernet  # noqa: E402

print("UDP payload   on the wire   goodput       packets/s")
for p in (18, 64, 256, 1024, 1472, 4096, 8192, 8972):
    print(f"{p:7} B  {ethernet.wire_bytes(p):10} B  {ethernet.goodput(p):6.2f} Gb/s  {ethernet.packets_per_second(p) / 1e6:7.2f} M")
