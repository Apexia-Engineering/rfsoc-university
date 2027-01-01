#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S7 module 4: is this board healthy enough to measure with? Temperatures, tile states, locks.

    python3 health.py                 temperatures only (any Linux on the board, no root needed)
    python3 health.py --tiles         also load the base overlay, start the clocks and check every tile
    python3 health.py --watch 600     a temperature every 10 s for 600 s, to see it settle
    python3 health.py --room 22       your room temperature in Celsius, for the sanity check

Temperatures come from Linux's driver for the chip's own monitor (xilinx-ams), through sysfs.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import time

IIO = "/sys/bus/iio/devices"
SENSOR_ERROR_C = 3.5          # DS926: the worst error of the PS monitor's temperature sensor
TJ_MAX_C = 100.0              # DS926: top of the operating range of an extended-temperature part
FAN_UP_C = 60.0               # where the strapping in UG1410's fan circuit makes the fan speed up


def temperatures(root: str = IIO) -> dict[str, float]:
    """Every temperature the chip's monitor offers, in Celsius, by name."""
    out = {}
    for raw in sorted(glob.glob(os.path.join(root, "iio:device*", "in_temp*_raw"))):
        stem = raw[:-len("_raw")]

        def read(suffix: str, default: str | None = None) -> str:
            path = stem + suffix
            if not os.path.exists(path):
                if default is None:
                    raise FileNotFoundError(path)
                return default
            with open(path) as f:
                return f.read().strip()

        name = read("_label", os.path.basename(stem))
        # The kernel's rule for these files: (raw + offset) x scale is in thousandths of a degree.
        out[name] = (float(read("_raw")) + float(read("_offset", "0"))) * float(read("_scale")) / 1000
    return out


def judge_temperature(c: float, room_c: float = 20.0) -> tuple[str, str]:
    """(normal, check or wrong; why)."""
    if c < room_c - SENSOR_ERROR_C:
        return "wrong", "colder than the room: a fan cannot do that, so the reading or its scaling is wrong"
    if c > TJ_MAX_C - SENSOR_ERROR_C:
        return "wrong", "at the limit of the operating range once you allow for sensor error: power off"
    if c > 85:
        return "check", "the fan is losing: look for a stopped fan, a blocked heatsink or a hot room"
    if c > FAN_UP_C:
        return "normal", "warm: the fan should be audibly faster"
    return "normal", "the fan should be at its slow speed"


def judge_tiles(status: dict) -> list[str]:
    """Problems in XRFdc_GetIPStatus's answer, in words."""
    bad = []
    for kind, first in (("ADC", 224), ("DAC", 228)):
        for i, t in enumerate(status[f"{kind}TileStatus"]):
            if not t["IsEnabled"]:
                continue
            if t["TileState"] != 15:
                bad.append(f"{kind} tile {first + i} stopped at state {t['TileState']} of 15"
                           + (": no clock, or its PLL has not locked" if 6 <= t["TileState"] <= 10 else ""))
            elif not t["PLLState"]:
                bad.append(f"{kind} tile {first + i} is running but its PLL is not locked")
    return bad


def main(argv: list[str] | None = None, root: str = IIO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tiles", action="store_true", help="also check the converter tiles (PYNQ on the ZCU208 or ZCU216, as root)")
    ap.add_argument("--watch", type=float, metavar="SECONDS", help="keep reading the temperatures")
    ap.add_argument("--room", type=float, default=20.0, help="room temperature in Celsius (default 20)")
    a = ap.parse_args(argv)
    good = True
    temps = temperatures(root)
    if not temps:
        print(f"no temperature sensor under {root}: this kernel does not offer the chip's monitor")
    for name, c in temps.items():
        verdict, why = judge_temperature(c, a.room)
        good &= verdict != "wrong"
        print(f"{name:12s} {c:6.1f} C  {verdict:6s} {why}")
    if a.watch:
        start = time.monotonic()
        while time.monotonic() - start < a.watch:
            time.sleep(10)
            print(f"{time.monotonic() - start:6.0f} s  " + "  ".join(f"{n} {c:.1f}" for n, c in temperatures(root).items()))
    if a.tiles:
        from pynq.overlays.base import BaseOverlay

        base = BaseOverlay("base.bit")
        base.init_rf_clks()
        time.sleep(1.0)
        bad = judge_tiles(base.radio.rfdc.IPStatus)
        good &= not bad
        print("\n".join(bad) if bad else "every enabled tile is running with its PLL locked")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
