#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read every status word xrfdc offers and say what it means. Works on a board and on the model.

    python3 health.py                      the model, healthy
    python3 health.py --reference 500      the model, with the clock chips sending 500 MHz
    python3 health.py --reference 0        the model, with the clock chips not programmed
    python3 health.py --board              the base overlay on an RFSoC 4x2 (as root)
"""
from __future__ import annotations

import argparse

MIXER_MODE_C2R = 2                              # xrfdc.MIXER_MODE_C2R
STAGES = [(2, "waiting for its power supplies"), (5, "adjusting its supplies"),
          (10, "waiting for a clock: no reference, or its PLL is not locked"),
          (13, "calibrating the ADC (about 63 ms in Gen 3)"),
          (14, "waiting for its AXI4-Stream reset to be released"), (15, "done")]


def stage(state: int) -> str:
    """The power-on sequence state in words (PG269, Power-on Sequence Steps)."""
    return next(text for last, text in STAGES if state <= last)


def cal_mode_for(signal_mhz: float, fs_mhz: float) -> int:
    """Calibration mode 1 suits a signal that lands from 0.4 to 0.5 fs, mode 2 one below 0.4 fs."""
    alias = abs(signal_mhz - round(signal_mhz / fs_mhz) * fs_mhz)
    return 1 if alias > 0.4 * fs_mhz else 2


def report(rfdc, fabric_mhz: float = 307.2, signal_mhz: float | None = None) -> list[tuple[str, str]]:
    """[(ok | note | BAD, text)] for every enabled tile."""
    out = []
    ip = rfdc.IPStatus
    for kind, tiles, states in (("ADC", rfdc.adc_tiles, ip["ADCTileStatus"]), ("DAC", rfdc.dac_tiles, ip["DACTileStatus"])):
        for i, st in enumerate(states):
            if not st["IsEnabled"]:
                continue
            tile, name = tiles[i], f"{kind} tile {(224 if kind == 'ADC' else 228) + i}"
            out.append(("ok" if st["TileState"] == 15 else "BAD", f"{name}: state {st['TileState']}, {stage(st['TileState'])}"))
            lock = tile.PLLLockStatus
            if tile.ClockSource != 1:
                out.append(("note", f"{name}: PLLLockStatus {lock} means nothing here, the tile does not use its PLL"))
            elif lock != 2:
                out.append(("BAD", f"{name}: PLL not locked: were the clock chips programmed?"))
            else:
                out.append(("ok", f"{name}: PLL locked to whatever reference it is given"))
            if not tile.FIFOStatus:
                out.append(("BAD", f"{name}: its FIFO is off, so no samples move (SetupFIFO)"))
            for j in range(4):
                if not st["BlockStatusMask"] >> j & 1:
                    continue
                b, where = tile.blocks[j], f"{name} block {j}"
                factor = b.DecimationFactor if kind == "ADC" else b.InterpolationFactor
                msps = b.BlockStatus["SamplingFreq"] * 1000 / factor
                # The driver counts 16-bit words. An ADC here has one stream for I and one for Q, and a DAC
                # takes both on one stream, so with I/Q data two of its words make one sample.
                iq_dac = kind == "DAC" and b.MixerSettings["MixerMode"] == MIXER_MODE_C2R
                words = b.FabRdVldWords if kind == "ADC" else b.FabWrVldWords
                need = msps / (words / 2 if iq_dac else words)
                fits = abs(need - fabric_mhz) < 1e-3
                out.append(("ok" if fits else "BAD", f"{where}: {msps:.1f} MSPS complex after x{factor}, needs a {need:.1f} MHz stream clock"
                            + ("" if fits else f", but the fabric runs at {fabric_mhz} MHz")))
                m = b.MixerSettings
                if m["EventSource"] != 0:
                    out.append(("note", f"{where}: mixer stored at {m['Freq']:.1f} MHz; a change needs UpdateEvent(EVENT_MIXER)"))
                if kind == "ADC" and signal_mhz is not None and b.CalibrationMode not in (0, cal_mode_for(signal_mhz, b.BlockStatus["SamplingFreq"] * 1000)):
                    out.append(("note", f"{where}: calibration mode {b.CalibrationMode}, but {signal_mhz:g} MHz calls for mode "
                                f"{cal_mode_for(signal_mhz, b.BlockStatus['SamplingFreq'] * 1000)}; set it, then StartUp() the tile"))
    return out


def model(reference: float):
    import rfdc_model as rm
    rf = rm.Rfdc(reference)
    for t in (rf.adc_tiles[0], rf.adc_tiles[2], rf.dac_tiles[0], rf.dac_tiles[2]):
        t.SetupFIFO(True)
        for b in filter(None, t.blocks):                # as the base overlay's driver sets them
            source = rm.EVNT_SRC_TILE if t.kind == "adc" else rm.EVNT_SRC_IMMEDIATE
            b.MixerSettings = {**b.MixerSettings, "EventSource": source, "Freq": -1228.8 if t.kind == "adc" else 1228.8}
            b.UpdateEvent(rm.EVENT_MIXER)
    return rf


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--reference", type=float, default=491.52, help="model only: MHz at the tiles' reference input")
    ap.add_argument("--signal", type=float, help="the RF frequency you care about, MHz")
    args = ap.parse_args()
    if args.board:
        from pynq.overlays.base import BaseOverlay
        base = BaseOverlay("base.bit")
        base.init_rf_clks()
        rf = base.radio.rfdc
    else:
        rf = model(args.reference)
    lines = report(rf, signal_mhz=args.signal)
    for level, text in lines:
        print(f"{level:5s}{text}")
    bad = sum(level == "BAD" for level, _ in lines)
    print(f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
