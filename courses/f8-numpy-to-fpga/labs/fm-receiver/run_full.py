# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run 40 ms of radio through the RTL, then measure the audio it produced.

    python3 run_full.py              your blocks in work/
    python3 run_full.py --solution   the reference

Takes a minute or two on Icarus: 76,800 input samples at 16 clocks each.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB / "tests"), str(LAB.parent)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solution", action="store_true")
    ap.add_argument("--ms", type=float, default=40)
    args = ap.parse_args()
    os.environ["F8_SRC"] = "solution" if args.solution else "work"
    import golden
    import test_fm

    case = test_fm.chain_case(args.ms / 1000, [16, 16])
    capture = LAB / "build" / "rtl_audio.json"
    capture.unlink(missing_ok=True)
    test_fm.simulate("full", case, "sv", capture=capture)
    audio = np.array(json.loads(capture.read_text(encoding="utf-8"))["m_audio"])
    want = case["outputs"]["m_audio"]
    (a1, a2), rest = golden.fit(audio, [1000.0, 2500.0])
    print(f"RTL: {len(audio)} audio samples, {int((audio != want).sum())} differ from the golden model")
    print(f"1000 Hz at {a1:.0f}, 2500 Hz at {a2:.0f}, everything else {rest:.2f} rms: {20 * np.log10(np.hypot(a1, a2) / 2**0.5 / rest):.1f} dB")


if __name__ == "__main__":
    main()
