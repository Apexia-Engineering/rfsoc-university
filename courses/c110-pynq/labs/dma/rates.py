#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is that transfer rate possible? Port, stream and transfer-size arithmetic.

    python3 rates.py                                    the streams and ports of this course
    python3 rates.py --bytes 65536 --seconds 120e-6     judge a transfer you timed

Every number is width times clock. Nothing here was measured.
"""
from __future__ import annotations

import argparse

AXI_MAX_MHZ = 333.0  # DS926, maximum AXI interface clock between PS and PL
DDR_MTS, DDR_BYTES = 2400, 8  # PS DDR4 on the RFSoC 4x2: DDR4-2400, 64 bits


def port_mbs(bits: int = 128, mhz: float = AXI_MAX_MHZ) -> float:
    """The most one AXI port can carry in one direction, in MB/s: one beat on every clock."""
    return bits / 8 * mhz


def stream_mbs(msps: float, bytes_per_sample: int = 4) -> float:
    """What a stream of samples needs, in MB/s. Complex 16-bit samples are 4 bytes."""
    return msps * bytes_per_sample


def transfer_us(nbytes: float, mbs: float, overhead_us: float) -> float:
    """Time for one transfer: a fixed cost for the Python and register work, then the data."""
    return overhead_us + nbytes / mbs


def effective_mbs(nbytes: float, mbs: float, overhead_us: float) -> float:
    return nbytes / transfer_us(nbytes, mbs, overhead_us)


def half_rate_bytes(mbs: float, overhead_us: float) -> float:
    """The transfer size at which half the port's rate is lost to overhead."""
    return mbs * overhead_us


def judge(nbytes: float, seconds: float, bits: int = 128, mhz: float = AXI_MAX_MHZ) -> str:
    rate, top = nbytes / seconds / 1e6, port_mbs(bits, mhz)
    if rate > top:
        return f"{rate:.0f} MB/s is impossible: {bits} bits at {mhz:g} MHz carries {top:.0f} MB/s. Check what you timed"
    return f"{rate:.0f} MB/s is {100 * rate / top:.1f} % of the port's {top:.0f} MB/s"


def table() -> str:
    top = port_mbs()
    rows = [
        ("one HP port, 128 bits at 333 MHz, one direction", top),
        ("the base overlay's radio port, 128 bits at 310 MHz", port_mbs(mhz=310)),
        ("PS DDR4-2400, 64 bits, reads and writes together", DDR_MTS * DDR_BYTES),
        ("one channel at 2457.6 MSPS complex", stream_mbs(2457.6)),
        ("one channel at 307.2 MSPS complex (decimate by 16)", stream_mbs(307.2)),
        ("one channel at 15.36 MSPS complex", stream_mbs(15.36)),
    ]
    return "\n".join(f"{name:52}{mbs:9.1f} MB/s {100 * mbs / top:7.1f} % of one port" for name, mbs in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bytes", type=float)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--bits", type=int, default=128)
    ap.add_argument("--mhz", type=float, default=AXI_MAX_MHZ)
    a = ap.parse_args()
    print(judge(a.bytes, a.seconds, a.bits, a.mhz) if a.bytes and a.seconds else table())


if __name__ == "__main__":
    main()
