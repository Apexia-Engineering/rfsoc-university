# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A few typical values from AMD's RFSoC data sheet, DS926, that the F5 labs use.

They are for the dual RF-ADC tiles of the ZU4xDR parts, such as the XCZU48DR on the RFSoC 4x2 and
the ZCU208. Conditions: 5.0 GSPS, AutoCal calibration, attenuator (DSA) at 0 dB, a tone at -1 dBFS
unless the name says otherwise. Keys are input frequencies in MHz. Typical means typical: read the
data sheet for the guaranteed values, and for the conditions in full.
"""
import math

FS_MSPS = 5000.0
FULL_SCALE_DBM = 1.0                # into 100 ohms, DSA at 0 dB

# Noise density averaged over the first Nyquist zone, dBFS/Hz.
NSD_IDLE = -154.0                   # input at -35 dBFS: the converter's own floor
NSD_EXTERNAL_CLOCK = {240: -154.0, 1900: -152.5, 2400: -152.0, 3500: -151.0, 4900: -149.0, 5900: -147.0}
NSD_INTERNAL_PLL = {240: -154.0, 1900: -151.0, 2400: -150.0, 3500: -149.0, 4900: -147.0, 5900: -145.0}

# Distortion and spurs, dBc except OIS, which is dBFS.
HD2 = {240: -87.0, 1900: -71.0, 2400: -67.0, 3500: -59.0, 4900: -56.0, 5900: -52.0}
HD3 = {240: -77.0, 1900: -65.0, 2400: -65.0, 3500: -71.0, 4900: -69.0, 5900: -58.0}
GTIS = {240: -92.0, 1900: -88.0, 2400: -87.0, 3500: -84.0, 4900: -81.0, 5900: -78.0}
OIS_DBFS = {240: -86.0, 1900: -86.0, 2400: -86.0, 3500: -85.0, 4900: -84.0, 5900: -82.0}

# The tile PLL's phase noise, dBc/Hz against offset in Hz, normalized to a 1 GHz carrier.
PLL_PHASE_NOISE = [(100e3, -127.0), (1e6, -130.7), (2.5e6, -136.0), (10e6, -148.1)]
# And its reference spurs, at whole multiples of the reference from the carrier, for a 1 GHz carrier.
PLL_REF_SPUR_NEAR = -70.0           # dBc, offsets below 800 MHz
PLL_REF_SPUR_FAR = -80.0            # dBc, offsets above 800 MHz


def at(table: dict, f_mhz: float) -> float:
    """A table value at f_mhz, by straight-line interpolation in dB, held flat past the ends."""
    fs = sorted(table)
    if f_mhz <= fs[0]:
        return table[fs[0]]
    if f_mhz >= fs[-1]:
        return table[fs[-1]]
    for a, b in zip(fs, fs[1:]):
        if a <= f_mhz <= b:
            return table[a] + (table[b] - table[a]) * (f_mhz - a) / (b - a)
    raise AssertionError("unreachable")


def ref_spur_dbc(f_mhz: float, offset_mhz: float) -> float:
    """Typical size of the PLL reference spur on an input at f_mhz. The same timing wobble is a bigger
    phase wobble on a faster input, so it grows by 20 log10 of the input frequency in GHz."""
    return (PLL_REF_SPUR_NEAR if offset_mhz < 800 else PLL_REF_SPUR_FAR) + 20 * math.log10(f_mhz / 1000)
