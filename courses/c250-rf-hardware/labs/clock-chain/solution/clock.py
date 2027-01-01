# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Phase noise through a clock chain. Needs NumPy.

    python3 solution/clock.py                   the 491.52 MHz tile reference, piece by piece
    python3 solution/clock.py --pfd 122.88 --icp 3      the same with other register settings
    python3 solution/clock.py --loops            jitter against loop bandwidth, two ways to change it
    python3 solution/clock.py --limits          one clock, four honest jitter numbers
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts  # noqa: E402


def scale_db(f_from, f_to):
    """What a multiplier or divider does to phase noise, in dB."""
    return 20 * math.log10(f_to / f_from)


def pll_noise(offset, f_vco, f_pd, fom, flicker):
    """A PLL's own noise inside its loop, dBc/Hz at the VCO. TI's two-term model."""
    flat = fom + 20 * math.log10(f_vco / f_pd) + 10 * math.log10(f_pd)
    near = flicker + 20 * math.log10(f_vco / 1e9) - 10 * math.log10(offset / 1e4)
    return power_sum(flat, near)


def power_sum(*db):
    """Add noises that have nothing to do with each other."""
    return 10 * math.log10(sum(10 ** (x / 10) for x in db))


def rms_jitter_fs(offsets, dbc, carrier, lo, hi):
    """Jitter from lo to hi. dbc holds the phase noise at each offset, one side of the carrier."""
    o = np.geomspace(lo, hi, 4001)
    lin = 10 ** (np.interp(np.log10(o), np.log10(offsets), dbc) / 10)
    area = float(np.sum((lin[1:] + lin[:-1]) / 2 * np.diff(o)))
    return math.sqrt(2 * area) / (2 * math.pi * carrier) * 1e15


def min_sine_vppd(hz, slew_v_per_ns):
    """The smallest sine, in volts peak to peak, whose steepest point reaches this slew rate."""
    return slew_v_per_ns * 1e9 / (math.pi * hz)


# ---- given: the loop, and the report
def look_up(part, offset, f_to):
    x, y = zip(*part["noise"])
    return float(np.interp(math.log10(offset), np.log10(x), y)) + scale_db(part["f"], f_to)


def kvco(f_vco):
    """Gain of the LMX2594's VCO in Hz per volt. It is a different core, with a different gain, in each range."""
    lo, hi, k_lo, k_hi = next(r for r in parts.LMX_KVCO if r[0] <= f_vco <= r[1])
    return k_lo + (k_hi - k_lo) * (f_vco - lo) / (hi - lo)


def open_loop(offset, f_pd, f_vco, icp):
    """Once around the loop: charge pump, filter, VCO (which integrates), divide by N."""
    p, s = parts.LMX_LOOP, 2j * math.pi * offset
    z = 1 / (s * p["C1"] + 1 / (p["R2"] + 1 / (s * p["C2"])) + 1 / (p["R3"] + 1 / (s * p["C3"])))
    return icp * z / (1 + s * p["C3"] * p["R3"]) * kvco(f_vco) / s / (f_vco / f_pd)


def loop_point(f_pd, f_vco=7864.32e6, icp=parts.LMX_ICP):
    """(bandwidth in Hz, phase margin in degrees): where the loop gain falls to 1, and how far from oscillating."""
    f = np.geomspace(1e3, 1e7, 40001)
    g = open_loop(f, f_pd, f_vco, icp)
    k = int(np.argmin(np.abs(np.log(np.abs(g)))))
    return float(f[k]), float(180 + np.rad2deg(np.angle(g[k])))


def designed_loop(offset, bandwidth, margin_deg=69):
    """The same for a filter that somebody designed for this bandwidth and margin. Second-order loop."""
    b = math.tan(math.radians(45 + margin_deg / 2))
    g = lambda f: (1 + 1j * f * b / bandwidth) / ((1j * f) ** 2 * (1 + 1j * f / (b * bandwidth)))
    return g(offset) / abs(g(bandwidth))


def budget(offset, f_pd=24.576e6, f_vco=7864.32e6, f_out=491.52e6, icp=parts.LMX_ICP, bandwidth=None):
    """The four contributions at the LMX2594's output, dBc/Hz. With a bandwidth, a new filter is designed for it."""
    g = designed_loop(offset, bandwidth) if bandwidth else open_loop(offset, f_pd, f_vco, icp)
    follow = 20 * math.log10(abs(g / (1 + g)))           # what the loop takes from the reference and the PLL
    correct = 20 * math.log10(abs(1 / (1 + g)))          # what it leaves of the VCO
    down = scale_db(f_vco, f_out)
    return {
        "reference": look_up(parts.LMK, offset, f_out) + follow,
        "PLL": pll_noise(offset, f_vco, f_pd, parts.LMX_FOM, parts.LMX_FLICKER) + follow + down,
        "VCO": look_up(parts.LMX_VCO, offset, f_out) + correct,
        "divider": parts.LMX_DIVIDER_FLOOR,
    }


GRID = np.geomspace(1e3, 2e7, 241)


def total_fs(**kw):
    return rms_jitter_fs(GRID, [power_sum(*budget(o, **kw).values()) for o in GRID], 491.52e6, 12e3, 2e7)


def report(f_pd, icp):
    rows = [budget(o, f_pd, icp=icp) for o in GRID]
    bw, margin = loop_point(f_pd, icp=icp)
    print("LMX2594 at 491.52 MHz (model, data sheet typicals), dBc/Hz")
    print(f"phase detector {f_pd / 1e6:g} MHz, charge pump {icp * 1e3:g} mA: loop bandwidth {bw / 1e3:.1f} kHz, phase margin {margin:.0f} degrees")
    print("   offset " + "".join(f"{k:>11s}" for k in rows[0]) + "      total")
    for o in (1e3, 1e4, 3e4, 1e5, 1e6, 1e7):
        b = budget(o, f_pd, icp=icp)
        print(f"{o / 1e3:6.0f} kHz " + "".join(f"{v:11.1f}" for v in b.values()) + f"{power_sum(*b.values()):11.1f}")
    for k in rows[0]:
        print(f"  {k:10s} {rms_jitter_fs(GRID, [r[k] for r in rows], 491.52e6, 12e3, 2e7):6.1f} fs")
    print(f"  {'together':10s} {total_fs(f_pd=f_pd, icp=icp):6.1f} fs   12 kHz to 20 MHz")


def loops():
    print("jitter at 491.52 MHz, 12 kHz to 20 MHz (model)")
    print("the CLK104's filter, other register settings")
    print("  phase detector  charge pump  loop bandwidth  phase margin     jitter")
    for pd, icp in ((24.576e6, 3e-3), (24.576e6, 15e-3), (122.88e6, 3e-3), (245.76e6, 3e-3), (245.76e6, 15e-3)):
        bw, margin = loop_point(pd, icp=icp)
        print(f"{pd / 1e6:12.3f} MHz{icp * 1e3:10.0f} mA{bw / 1e3:12.1f} kHz{margin:10.0f} deg{total_fs(f_pd=pd, icp=icp):8.1f} fs")
    print("a new filter for each bandwidth, with 69 degrees of margin")
    print(f"{'loop bandwidth':>16s}{'24.576 MHz PFD':>17s}{'245.76 MHz PFD':>17s}")
    for bw in (23.1e3, 100e3, 200e3, 400e3, 1e6):
        print(f"{bw / 1e3:12.1f} kHz" + "".join(f"{total_fs(f_pd=pd, bandwidth=bw):14.1f} fs" for pd in (24.576e6, 245.76e6)))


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
        opt = dict(zip(a[::2], a[1::2]))
        report(float(opt.get("--pfd", 24.576)) * 1e6, float(opt.get("--icp", 3)) * 1e-3)
