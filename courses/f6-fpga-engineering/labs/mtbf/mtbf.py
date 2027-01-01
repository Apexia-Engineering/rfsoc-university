#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Mean time between failures of a synchronizer, and the settling time a target needs.

    python mtbf.py --fclk 307.2 --fdata 10                     one synchronizer, 2 stages
    python mtbf.py --fclk 307.2 --fdata 10 --route 2.0         the same, with its flip-flops far apart
    python mtbf.py --fclk 500 --fdata 50 --stages 3 --count 200
    python mtbf.py --fclk 307.2 --fdata 10 --target 1e9        settling time for a target, in years

    MTBF = exp(t / tau) / (Tw * fclk * fdata)

t is the time a metastable output has to settle: for each pair of flip-flops in
the chain, the clock period less the clock-to-output delay, the wire and the
setup time. Pairs add up.

ABOUT THE CONSTANTS. AMD does not print tau or Tw for UltraScale+. Vivado knows
them, and report_synchronizer_mtbf uses them. The defaults here are for learning:
tau is the 36.8 ps that Xilinx measured on a Virtex-II Pro flip-flop (XAPP094,
2005), and Tw is a round 100 ps. Use this to see what moves an MTBF and by how
much. Use Vivado's report for the number you sign.
"""
from __future__ import annotations

import argparse
import math

YEAR = 365.25 * 24 * 3600.0
TAU_NS = 0.0368      # XAPP094 table 1: XC2VP4, CLB flip-flop, 1.5 V
TW_NS = 0.100        # round number; the MTBF moves only in proportion to it
CLK2Q_NS = 0.08      # the same teaching delays as sta.py in this folder
SETUP_NS = 0.03


def settling_ns(fclk_mhz: float, stages: int = 2, route_ns: float = 0.2, after_ns: float = 0.0) -> float:
    """Time the chain gives a metastable first flip-flop, in ns.

    `after_ns` is extra time at the last stage: zero if you do not know it.
    """
    per_pair = 1000.0 / fclk_mhz - CLK2Q_NS - route_ns - SETUP_NS
    return max(per_pair, 0.0) * (stages - 1) + after_ns


def log10_mtbf_s(t_ns: float, fclk_mhz: float, fdata_mhz: float, tau_ns: float = TAU_NS, tw_ns: float = TW_NS, count: int = 1) -> float:
    """log10 of the MTBF in seconds. A logarithm, because the number itself overflows a float."""
    rate = tw_ns * 1e-9 * fclk_mhz * 1e6 * fdata_mhz * 1e6 * count
    return t_ns / tau_ns / math.log(10) - math.log10(rate)


def settling_for(target_s: float, fclk_mhz: float, fdata_mhz: float, tau_ns: float = TAU_NS, tw_ns: float = TW_NS, count: int = 1) -> float:
    """Settling time in ns that gives an MTBF of target_s seconds."""
    return tau_ns * math.log(target_s * tw_ns * 1e-9 * fclk_mhz * 1e6 * fdata_mhz * 1e6 * count)


def words(log10_s: float) -> str:
    """An MTBF in a unit a person can picture."""
    if log10_s < 6:
        s = 10**log10_s
        for unit, size in (("days", 86400.0), ("hours", 3600.0), ("minutes", 60.0), ("s", 1.0), ("ms", 1e-3), ("us", 1e-6)):
            if s >= size:
                return f"{s / size:.3g} {unit}"
        return f"{s:.2g} s"
    y = log10_s - math.log10(YEAR)
    return f"{10**y:.3g} years" if y < 4 else f"10^{y:.1f} years"


def report(a: argparse.Namespace) -> str:
    t = settling_ns(a.fclk, a.stages, a.route)
    lg = log10_mtbf_s(t, a.fclk, a.fdata, a.tau / 1000, a.tw / 1000, a.count)
    out = [
        f"clock {a.fclk:g} MHz ({1000 / a.fclk:.3f} ns), data changes {a.fdata:g} million times a second, {a.stages} flip-flop{'s' if a.stages > 1 else ''}, {a.route:g} ns of wire",
        f"settling time {t:.3f} ns = {t / (a.tau / 1000):.1f} time constants of {a.tau:g} ps",
        f"MTBF {words(lg)}" + (f" for all {a.count} synchronizers together" if a.count > 1 else ""),
    ]
    if a.target:
        need = settling_for(a.target * YEAR, a.fclk, a.fdata, a.tau / 1000, a.tw / 1000, a.count)
        out.append(f"an MTBF of {a.target:g} years needs {need:.3f} ns of settling time: {'you have it' if t >= need else f'{need - t:.3f} ns short'}")
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fclk", type=float, required=True, help="destination clock, MHz")
    p.add_argument("--fdata", type=float, required=True, help="changes of the crossing signal, millions per second")
    p.add_argument("--stages", type=int, default=2, help="flip-flops in the chain (default 2)")
    p.add_argument("--route", type=float, default=0.2, help="wire between the flip-flops, ns (default 0.2, the same CLB)")
    p.add_argument("--count", type=int, default=1, help="how many such synchronizers the design has")
    p.add_argument("--tau", type=float, default=TAU_NS * 1000, help="settling time constant, ps")
    p.add_argument("--tw", type=float, default=TW_NS * 1000, help="capture window, ps")
    p.add_argument("--target", type=float, help="wanted MTBF in years")
    print(report(p.parse_args()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
