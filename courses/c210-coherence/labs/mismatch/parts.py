# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Numbers from real data sheets, each with its source. Nothing here is measured by the course."""

# Cables: delay per length, and how the electrical length moves with temperature.
CABLES = {
    # HUBER+SUHNER SUCOFLEX 104 data sheet: velocity of propagation 77 %, time delay 4.3 ns/m
    "sucoflex-104": {"ps_per_mm": 4.3, "source": "HUBER+SUHNER SUCOFLEX 104"},
    # HUBER+SUHNER SUCOFORM 86 data sheet: 4.2 ns/m, 400 ppm from -55 to 125 deg C, 5 deg/GHz bending
    "sucoform-86": {"ps_per_mm": 4.2, "ppm_range": 400, "bend_deg_per_ghz": 5.0,
                    "source": "HUBER+SUHNER SUCOFORM_86_CT"},
    # Smiths Interconnect, "Phase stability over temperature", cable LL142, dielectric constant 1.478.
    # Read from the chart: about 1700 ppm longer at 10 deg C than at 22, and 212 ppm longer at 80.
    "ll142": {"ps_per_mm": 1.478**0.5 / 0.299792458, "ppm_10_to_22": -1700, "ppm_22_to_80": 212,
              "source": "Smiths Interconnect, LL142 phase versus temperature"},
}

# Mini-Circuits ZN8PD-642W-S+, an 8-way splitter for 1.8 to 6.4 GHz: port-to-port mismatch.
SPLITTER = {
    (1800, 3200): {"phase_typ": 2.0, "phase_max": 8.0, "amp_typ": 0.15, "amp_max": 0.5},
    (3200, 6400): {"phase_typ": 5.0, "phase_max": 12.0, "amp_typ": 0.30, "amp_max": 0.7},
}

# AMD DS926, ZU4xDR clocking table: channel to channel delay skew on one device after MTS.
MTS_SAMPLES = 1          # +-1 / fs in general
MTS_FORWARDED_PS = 10    # +-10 ps with the clock forwarded from the center tiles


def splitter(f_mhz: float) -> dict:
    """The data sheet row that covers f_mhz."""
    for (lo, hi), row in SPLITTER.items():
        if lo <= f_mhz <= hi:
            return row
    raise ValueError(f"{f_mhz} MHz is outside the splitter's 1800 to 6400 MHz")
