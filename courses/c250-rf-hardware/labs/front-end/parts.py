# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Parts for the front-end lab. Every number is from the data sheet named beside it, or says it is not.

A Stage has a small-signal gain and noise figure, and two things that matter in an accident: how its
output behaves when the input is far too strong, and the level at its own input that may damage it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

INF = float("inf")


@dataclass
class Stage:
    name: str
    gain_db: float                      # small signal. A loss is negative
    nf_db: float                        # for a passive part this equals its loss
    psat_dbm: float = INF               # the most an amplifier can put out
    limit_curve: list = field(default_factory=list)   # (input dBm, loss dB) for a limiter
    max_in_dbm: float = INF             # absolute maximum at the input

    def out(self, pin_dbm: float) -> float:
        """Output level for any input level, small or huge."""
        if self.limit_curve:
            x, loss = zip(*self.limit_curve)
            return pin_dbm - float(np.interp(pin_dbm, x, loss))
        linear = pin_dbm + self.gain_db
        if self.psat_dbm == INF:
            return linear
        # Rapp's model of a saturating amplifier with p = 3: 1 dB of compression 1 dB below saturation
        return linear - 10 / 3 * np.log10(1 + 10 ** (0.3 * (linear - self.psat_dbm)))


def loss(name, db, max_in_dbm=INF):
    return Stage(name, -db, db, max_in_dbm=max_in_dbm)


# Skyworks SKY16603-632LF, 205442I. Loss against CW input at 2.6 GHz is read off figure 5 by eye, so
# trust it to half a decibel. 3.1 W CW maximum is +34.9 dBm.
LIMITER = Stage("limiter", -0.4, 0.4, max_in_dbm=34.9, limit_curve=[
    (-100, 0.4), (5, 0.4), (8, 1.1), (10, 2.6), (15, 5.6), (20, 7.9), (23, 8.6), (25, 10.2), (27, 12.0), (30, 13.1), (33, 13.3), (35, 13.1)])

# Analog Devices HMC8411LP2FE, Rev. D, 1 to 6 GHz, typical. Absolute maximum RF input +20 dBm.
LNA = Stage("LNA", 15.0, 1.7, psat_dbm=21.0, max_in_dbm=20.0)

# MACOM MABA-011118, Rev. V5: 1.9 dB typical from 4 to 7 GHz, 1.2 dB from 1 to 4 GHz. 1 W maximum.
BALUN = loss("balun", 1.2, max_in_dbm=30.0)

# Not a product: a 3300 to 4200 MHz filter like the one in ../s-params/data.
FILTER = loss("filter", 0.8)

# The RF-ADC as a last stage, AMD DS926, ZU4xDR dual tile. Full scale +1 dBm, idle noise -154 dBFS/Hz.
ADC_FULL_SCALE_DBM = 1.0
ADC_NSD_DBFS = -154.0
ADC_MAX_IN_DBM = 14.6                   # with the attenuator at 15 dB or more
KT_DBM = -174.0


def pad(db):
    return loss(f"{db:g} dB pad", db)


def adc():
    """Noise figure of the converter: how far its own noise stands above the thermal noise of 50 ohms."""
    return Stage("RF-ADC", 0.0, ADC_FULL_SCALE_DBM + ADC_NSD_DBFS - KT_DBM, max_in_dbm=ADC_MAX_IN_DBM)


DESIGNS = {
    "A, no protection": [LNA, FILTER, BALUN, adc()],
    "B, limiter in front": [LIMITER, LNA, FILTER, BALUN, adc()],
    "C, limiter and a pad": [LIMITER, LNA, pad(6), FILTER, BALUN, adc()],
    "D, limiter at both ends": [LIMITER, LNA, FILTER, LIMITER, BALUN, adc()],
    "E, two LNAs": [LIMITER, LNA, FILTER, LNA, LIMITER, BALUN, adc()],
    "F, two LNAs, 3 dB between": [LIMITER, LNA, pad(3), FILTER, LNA, LIMITER, BALUN, adc()],
}
