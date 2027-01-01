# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Phase noise through a clock chain. Complete the first five functions. Needs NumPy.

    python3 work/clock.py                   the RFSoC 4x2's tile reference, piece by piece
    python3 work/clock.py --pfd 245.76      the same with a faster phase detector
    python3 work/clock.py --loops            the same with other loop bandwidths
    python3 work/clock.py --limits          one clock, four honest jitter numbers
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts  # noqa: E402


def scale_db(f_from, f_to):
    """What a multiplier or divider does to phase noise, in dB."""
    return None  # your code


def pll_noise(offset, f_vco, f_pd, fom, flicker):
    """A PLL's own noise inside its loop, dBc/Hz at the VCO. TI's two-term model."""
    return None  # your code: the flat part grows with N and with the phase detector rate, the near part falls with offset


def power_sum(*db):
    """Add noises that have nothing to do with each other."""
    return None  # your code


def rms_jitter_fs(offsets, dbc, carrier, lo, hi):
    """Jitter from lo to hi. dbc holds the phase noise at each offset, one side of the carrier."""
    # Straight lines between the points on a log-log plot: interpolate dbc against log10(offset) on a fine
    # grid, turn it into power per hertz, integrate over offset, and count both sides of the carrier.
    return None  # your code


def min_sine_vppd(hz, slew_v_per_ns):
    """The smallest sine, in volts peak to peak, whose steepest point reaches this slew rate."""
    return None  # your code: the steepest slope of (V/2) sin(2 pi f t)


# ---- given: the loop, and the report
def look_up(part, offset, f_to):
    x, y = zip(*part["noise"])
    return float(np.interp(math.log10(offset), np.log10(x), y)) + scale_db(part["f"], f_to)


def loop_gains(offset, bandwidth, margin_deg):
    """|H| for what the loop follows, and |1 - H| for the VCO it corrects, both in dB. Second-order loop."""
    b = math.tan(math.radians(45 + margin_deg / 2))
    g = lambda f: (1 + 1j * f * b / bandwidth) / ((1j * f) ** 2 * (1 + 1j * f / (b * bandwidth)))
    k = 1 / abs(g(bandwidth))
    h = k * g(offset) / (1 + k * g(offset))
    return 20 * math.log10(abs(h)), 20 * math.log10(abs(1 - h))


def budget(offset, f_pd=24.576e6, f_vco=7864.32e6, f_out=491.52e6, bandwidth=parts.LMX_LOOP["bandwidth"]):
    """The four contributions at the LMX2594's output, dBc/Hz."""
    follow, correct = loop_gains(offset, bandwidth, parts.LMX_LOOP["margin_deg"])
    down = scale_db(f_vco, f_out)
    return {
        "reference": look_up(parts.LMK, offset, f_out) + follow,
        "PLL": pll_noise(offset, f_vco, f_pd, parts.LMX_FOM, parts.LMX_FLICKER) + follow + down,
        "VCO": look_up(parts.LMX_VCO, offset, f_out) + correct,
        "divider": parts.LMX_DIVIDER_FLOOR,
    }


def report(f_pd):
    grid = np.geomspace(1e3, 2e7, 241)
    rows = [budget(o, f_pd) for o in grid]
    print(f"LMX2594 at 491.52 MHz, phase detector at {f_pd / 1e6:g} MHz (model, data sheet typicals), dBc/Hz")
    print("   offset " + "".join(f"{k:>11s}" for k in rows[0]) + "      total")
    for o in (1e3, 1e4, 3e4, 1e5, 1e6, 1e7):
        b = budget(o, f_pd)
        print(f"{o / 1e3:6.0f} kHz " + "".join(f"{v:11.1f}" for v in b.values()) + f"{power_sum(*b.values()):11.1f}")
    total = 0.0
    for k in rows[0]:
        j = rms_jitter_fs(grid, [r[k] for r in rows], 491.52e6, 12e3, 2e7)
        total += j * j
        print(f"  {k:10s} {j:6.1f} fs")
    print(f"  {'together':10s} {math.sqrt(total):6.1f} fs   12 kHz to 20 MHz")


def loops():
    print("jitter at 491.52 MHz, 12 kHz to 20 MHz, in fs (model)")
    print(f"{'loop bandwidth':>16s}{'24.576 MHz PFD':>17s}{'245.76 MHz PFD':>17s}")
    grid = np.geomspace(1e3, 2e7, 241)
    for bw in (32.7e3, 100e3, 200e3, 400e3, 1e6):
        js = [rms_jitter_fs(grid, [power_sum(*budget(o, pd, bandwidth=bw).values()) for o in grid], 491.52e6, 12e3, 2e7) for pd in (24.576e6, 245.76e6)]
        print(f"{bw / 1e3:12.1f} kHz" + "".join(f"{j:17.1f}" for j in js))


def limits():
    x, y = zip(*parts.LMX_7G5["noise"])
    print("LMX2594 at 7.5 GHz, one phase noise curve from TI's figure 8")
    for lo, hi, who in ((1e2, 1e8, "the data sheet's headline"), (1.2e4, 2e7, "the telecom habit"), (1e6, 2e7, "looks great in a brochure"), (1e3, 1e5, "the skirt alone")):
        print(f"  {lo / 1e3:6g} kHz to {hi / 1e6:5g} MHz  {rms_jitter_fs(x, y, parts.LMX_7G5['f'], lo, hi):5.1f} fs   {who}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--limits"]:
        limits()
    elif a[:1] == ["--loops"]:
        loops()
    else:
        report(float(a[1]) * 1e6 if a[:1] == ["--pfd"] else 24.576e6)
