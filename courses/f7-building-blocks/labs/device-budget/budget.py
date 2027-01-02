# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Will it fit, and can the data get through? Sums to do before any design work.

    python3 budget.py rates --msps 4915.2 --clock 307.2           one 16-bit stream
    python3 budget.py rates --msps 4915.2 --clock 307.2 --channels 4
    python3 budget.py fit receiver.csv                            a list of blocks against the chip

Device numbers are from AMD DS889, table 2. The 80 % line is from AMD's timing closure guide
(UG1292), which advises against filling LUTs and memories or DSP slices past 80 % at the same time.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

DEVICES = {
    "XCZU48DR": {"lut": 425_280, "ff": 850_560, "bram": 1080, "uram": 80, "dsp": 4272, "mmcm": 8},
    "XCZU49DR": {"lut": 425_280, "ff": 850_560, "bram": 1080, "uram": 80, "dsp": 4272, "mmcm": 8},
    "XCZU42DR": {"lut": 223_680, "ff": 447_360, "bram": 648, "uram": 160, "dsp": 1872, "mmcm": 5},
}
KINDS = ["lut", "ff", "bram", "uram", "dsp"]
BRAM_BITS, URAM_BITS = 36 * 1024, 288 * 1024
DDR_PEAK = 2400e6 * 64  # bits a second: DDR4 at 2400 Mb/s a pin, 64 bits wide, the PS controller's best


def rates(msps: float, clock: float, bits: int = 16, channels: int = 1, part: str = "XCZU48DR") -> dict:
    """What a stream of `bits`-bit samples asks of the chip."""
    dev = DEVICES[part]
    bps = msps * 1e6 * bits * channels
    per_clock = math.ceil(msps / clock - 1e-9)
    return {
        "gbps": bps / 1e9,
        "per_clock": per_clock,
        "bus_bits": per_clock * bits,
        "bram_us": dev["bram"] * BRAM_BITS / bps * 1e6,
        "uram_us": dev["uram"] * URAM_BITS / bps * 1e6,
        "ddr_share": bps / DDR_PEAK,
        "dsp_per_sample": dev["dsp"] / (per_clock * channels),
    }


def read(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = [{k: (v.strip() if k == "block" else float(v or 0)) for k, v in r.items()} for r in csv.DictReader(f)]
    return rows


def totals(rows: list[dict]) -> dict:
    return {k: sum(r["count"] * r[k] for r in rows) for k in KINDS}


def verdict(used: dict, part: str = "XCZU48DR") -> list[str]:
    dev, out = DEVICES[part], []
    share = {k: used[k] / dev[k] for k in KINDS}
    out += [f"does not fit: {k.upper()} needs {share[k]:.0%} of the chip" for k in KINDS if share[k] > 1]
    hard = max(share["bram"], share["uram"], share["dsp"])
    if not out and share["lut"] > 0.8 and hard > 0.8:
        out.append("LUTs and hard blocks are both past 80 %: expect not to close timing")
    elif not out and max(share["lut"], hard) > 0.8:
        out.append("something is past 80 %: possible, with the rest kept low and a slower clock")
    return out or ["fits, with room to place it well"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--part", choices=sorted(DEVICES), default="XCZU48DR")
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("rates")
    r.add_argument("--msps", type=float, required=True, help="samples a second on each channel, in millions")
    r.add_argument("--clock", type=float, required=True, help="fabric clock, MHz")
    r.add_argument("--bits", type=int, default=16)
    r.add_argument("--channels", type=int, default=1)
    f = sub.add_parser("fit")
    f.add_argument("csv", type=Path)
    args = ap.parse_args()
    if args.what == "rates":
        x = rates(args.msps, args.clock, args.bits, args.channels, args.part)
        print(f"{args.channels} x {args.msps:g} MSPS x {args.bits} bits = {x['gbps']:.1f} Gb/s on {args.part}")
        print(f"  {x['per_clock']} samples per clock, a {x['bus_bits']}-bit bus for each channel")
        print(f"  all {DEVICES[args.part]['bram']} block RAMs hold {x['bram_us']:.0f} us, all {DEVICES[args.part]['uram']} UltraRAMs {x['uram_us']:.0f} us")
        print(f"  {x['ddr_share']:.0%} of the PS DDR4's peak rate" + ("  <- cannot be written to memory" if x["ddr_share"] > 1 else ""))
        print(f"  {x['dsp_per_sample']:.0f} DSP slices for each sample that arrives in a clock")
        return
    rows = read(args.csv)
    dev, used = DEVICES[args.part], totals(rows)
    print(f"{'block':<26}{'count':>6}" + "".join(f"{k.upper():>9}" for k in KINDS))
    for row in rows:
        print(f"{row['block']:<26}{row['count']:>6.0f}" + "".join(f"{row['count'] * row[k]:>9g}" for k in KINDS))
    print(f"{'total':<32}" + "".join(f"{used[k]:>9g}" for k in KINDS))
    print(f"{'of ' + args.part:<32}" + "".join(f"{used[k] / dev[k]:>8.1%} "[:9].rjust(9) for k in KINDS))
    print("\n".join(verdict(used, args.part)))


if __name__ == "__main__":
    main()
