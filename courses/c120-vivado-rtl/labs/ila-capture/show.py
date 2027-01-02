#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Print the samples around the trigger.   python3 show.py captures/worker.csv"""
import sys

from capture import load

cap = load(sys.argv[1])
first = max(0, cap.trigger - 2)
span = range(first, min(len(cap), first + 12))
print(f"{'sample':10}" + "".join(f"{i:>6}" for i in span) + f"     trigger at {cap.trigger}")
for name, v in cap.probes.items():
    print(f"{name:10}" + "".join(f"{v[i]:>6X}" for i in span))
