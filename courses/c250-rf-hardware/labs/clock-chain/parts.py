# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Clock parts for the lab: phase noise tables as (offset Hz, dBc/Hz), typical values.

LMK04828   TI SNAS605AS, closed loop at 245.76 MHz from VCO0, HSDS 8 mA outputs, and the noise floor at
           20 MHz. TI measured it with a 122.88 MHz VCXO, the boards in this course use 160 MHz.
LMX2594    TI SNAS696C: PLL figure of merit, 1/f noise, VCO1 at 8 GHz, closed loop at 7.5 GHz (figure 8,
           markers), divider floor at 0.49 GHz (figure 21, read by eye).
LMX_KVCO   TI SNAS696C, table 7: gain of the VCO core that covers this frequency, straight line between the ends.
LMX_LOOP   AMD UG1437, table 4: the loop filter on the CLK104. AMD gives it 32.7 kHz and 69 degrees, at a 15 GHz VCO.
LMX_ICP    3 mA: AMD's table, and what PYNQ's LMX2594_491.52.txt sets (register R14, CPG = 4).
RF_ADC_PLL AMD DS926, ZU4xDR, normalized to a 1 GHz carrier.
"""
LMK = {"f": 245.76e6, "noise": [(1e3, -124.3), (1e4, -134.7), (1e5, -136.5), (1e6, -148.4), (1e7, -159.1), (2e7, -159.3)]}
LMK_JITTER_FS = 99                      # the same table: HSDS 8 mA, 12 kHz to 20 MHz

LMX_FOM = -236.0                        # dBc/Hz, flat part, normalized to 1 Hz
LMX_FLICKER = -129.0                    # dBc/Hz at 10 kHz offset and 1 GHz
LMX_VCO = {"f": 8e9, "noise": [(1e4, -80), (1e5, -107), (1e6, -128), (1e7, -148), (9e7, -157)]}
LMX_KVCO = [(7500e6, 8600e6, 73e6, 114e6), (13900e6, 15000e6, 182e6, 239e6)]     # from, to, Hz per volt at each end
LMX_LOOP = {"C1": 2200e-12, "R2": 180.0, "C2": 180e-9, "R3": 180.0, "C3": 1800e-12}
LMX_LOOP_AMD = {"f_vco": 15e9, "f_pd": 24.576e6, "bandwidth": 32.7e3, "margin_deg": 69}
LMX_ICP = 3e-3                          # amperes, effective charge pump current
LMX_DIVIDER_FLOOR = -162.0
LMX_7G5 = {"f": 7.5e9, "noise": [(1e2, -90.1), (1e3, -100.4), (1e4, -110.6), (1e5, -113.7), (1e6, -125.1), (1e7, -149.3), (4e7, -154.8), (1e8, -155.1)]}
LMX_7G5_JITTER_FS = 44.1                # printed on the same figure, 100 Hz to 100 MHz

RF_ADC_PLL = {"f": 1e9, "noise": [(1e5, -127.0), (1e6, -130.7), (2.5e6, -136.0), (1e7, -148.1)]}
RF_CLOCK_MIN_SLEW = 4.0                 # V/ns, DS926
RF_CLOCK_VPPD = (0.9, 2.8)              # volts peak to peak differential, DS926
