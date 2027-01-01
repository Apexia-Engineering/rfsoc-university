# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Decoupling and power-up order for an RFSoC's converter supplies. Needs NumPy.

    python3 solution/power.py            impedance of two decoupling networks
    python3 solution/power.py --order    check three power-up logs against DS926
"""
import math
import sys

import numpy as np

# AMD UG583, Gen 3: most ripple allowed from 0.1 to 15 MHz, in volts peak to peak
RIPPLE_V = {"ADC_AVCC": 0.25e-3, "ADC_AVCCAUX": 1.2e-3, "DAC_AVCC": 0.32e-3, "DAC_AVCCAUX": 1.0e-3, "DAC_AVTT": 2.0e-3, "VCCINT_AMS": 20e-3}


def resonance_hz(c, l):
    """Where a capacitor and its own inductance cancel. Above this it is an inductor."""
    return 1 / (2 * math.pi * math.sqrt(l * c))


def capacitor(f, c, esr, esl):
    """Impedance of one real capacitor: three parts in series. f may be an array."""
    w = 2 * np.pi * np.asarray(f, float)
    return esr + 1j * (w * esl - 1 / (w * c))


def parallel(*zs):
    """Impedance of branches side by side. Complex numbers, or the peaks between capacitors vanish."""
    return 1 / sum(1 / z for z in zs)


def target_ohms(ripple_v, current_step_a):
    """The largest supply impedance that keeps this step of current inside this ripple."""
    return ripple_v / current_step_a


def check_order(times_ms):
    """Problems in a power-up log for a Gen 3 RFSoC, as a list of strings. times_ms maps a rail or a
    signal to when it arrives. DS926: ADC_AVCCAUX before ADC_AVCC is required. The PL order is
    VCCINT, VCCBRAM, VCCAUX, VCCO, recommended. RF input and RF clock only after the ADC supplies.
    """
    found = []

    def after(late, early, why):
        if late in times_ms and early in times_ms and times_ms[late] <= times_ms[early]:
            found.append(f"{late} is up before {early}: {why}")

    after("ADC_AVCC", "ADC_AVCCAUX", "required order")
    for a, b in (("VCCINT", "VCCBRAM"), ("VCCBRAM", "VCCAUX"), ("VCCAUX", "VCCO")):
        if a in times_ms and b in times_ms and times_ms[b] < times_ms[a]:
            found.append(f"{b} is up before {a}: recommended order")
    for supply in ("ADC_AVCCAUX", "ADC_AVCC"):
        after("RF input", supply, "can damage the input")
    after("RF clock", "ADC_AVCCAUX", "no clock before its supply")
    return found


# ---- given
def network(f, small=True):
    """Ten 10 uF capacitors and a regulator, with or without ten 10 nF ones. Inductances include the mounting."""
    w = 2 * np.pi * np.asarray(f, float)
    regulator = 1e-3 + 1j * w * 20e-9
    z = [regulator, capacitor(f, 10e-6, 4e-3, 1.5e-9) / 10]
    if small:
        z.append(capacitor(f, 10e-9, 15e-3, 0.9e-9) / 10)
    return parallel(*z)


LOGS = {
    "bench supply, all at once": {"VCCINT": 1, "VCCBRAM": 1, "VCCAUX": 1, "VCCO": 1, "ADC_AVCCAUX": 1, "ADC_AVCC": 1, "RF clock": 30, "RF input": 500},
    "sequencer, as designed": {"VCCINT": 2, "VCCBRAM": 2, "VCCAUX": 5, "VCCO": 8, "ADC_AVCCAUX": 5, "ADC_AVCC": 8, "RF clock": 30, "RF input": 500},
    "sequencer, generator left on": {"VCCINT": 2, "VCCBRAM": 2, "VCCAUX": 5, "VCCO": 8, "ADC_AVCCAUX": 5, "ADC_AVCC": 8, "RF clock": 30, "RF input": 0},
}

if __name__ == "__main__":
    if sys.argv[1:2] == ["--order"]:
        for name, log in LOGS.items():
            bad = check_order(log)
            print(f"{name}: {'ok' if not bad else ''}")
            for b in bad:
                print(f"    {b}")
    else:
        print("impedance in milliohms      10 uF only   with ten 10 nF added")
        for f in (0.1e6, 1e6, 5e6, 15e6, 52e6, 100e6, 200e6):
            a, b = (abs(network(f, s)) * 1e3 for s in (False, True))
            print(f"  {f / 1e6:6.1f} MHz          {a:10.1f}   {b:10.1f}")
