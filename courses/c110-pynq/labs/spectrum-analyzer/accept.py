#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the capstone's six acceptance tests and save the evidence.

    python3 accept.py --fake                        on the model, no board
    python3 accept.py --fake --fault iq-swapped     on a broken model, to see what it looks like
    python3 accept.py --board --lab101 -15.1        on the RFSoC 4x2, DAC_A looped to ADC_A

On the board it tells you when to move a cable. The spectra and the JSON go to build/capture, which
capstone/model/acceptance.py can judge again later, on any machine.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import analyzer
import fake_core
import regs

import acceptance  # capstone/model, put on the path by analyzer

HERE = Path(__file__).resolve().parent
PAIR = (acceptance.TONE_MHZ - acceptance.SPLIT_MHZ / 2, acceptance.TONE_MHZ + acceptance.SPLIT_MHZ / 2)


class FakeBench:
    """Stands in for the transmitters, the cables and the person who moves them."""
    source = "simulated"
    known_spurs = ()

    def __init__(self, fault=None, amp=0.25):
        self.amp = amp
        self.core, self.an = fake_core.fake_analyzer(fault=fault)

    def tone(self):
        self.core.tones = [(acceptance.TONE_MHZ, self.amp)]

    def two_tones(self):
        self.core.tones = [(f, self.amp / 2) for f in PAIR]

    def quiet(self):
        self.core.tones = []

    def lab101(self):
        return acceptance.lab_101_level(acceptance.TONE_MHZ, self.amp)


class BoardBench:
    source = "board"
    known_spurs = (1228.8,)         # fs / 4, where the offset of the ADC's interleaved halves lands

    def __init__(self, lab101: float):
        self.level = lab101
        self.ol, self.an = analyzer.open_overlay()
        self.tx = self.ol.radio.transmitter.channel

    def _set(self, channel, mhz, gain):
        self.tx[channel].control.gain = gain
        self.tx[channel].dac_block.MixerSettings["Freq"] = mhz      # DAC mixers apply a change at once
        self.tx[channel].control.enable = gain > 0

    def tone(self):
        input("DAC_A to ADC_A, as in course 101. Then press Enter. ")
        self._set(0, 0.0, 0.0)
        self._set(1, acceptance.TONE_MHZ, 0.25)

    def two_tones(self):
        input("DAC_A and DAC_B into a combiner, its output to ADC_A. Then press Enter. ")
        self._set(1, PAIR[0], 0.125)
        self._set(0, PAIR[1], 0.125)

    def quiet(self):
        self._set(0, 0.0, 0.0)
        self._set(1, 0.0, 0.0)
        input("Take the cable off ADC_A and put a 50 ohm terminator on it. Then press Enter. ")

    def lab101(self):
        return self.level


def collect(bench, soak_s: float | None = None) -> acceptance.Capture:
    """Every measurement the six tests need, in an order that moves the cables twice."""
    an = bench.an
    cap = acceptance.Capture(flow="110 PYNQ", source=bench.source, nco_mhz=an.centre)
    cap.identity(an.core.bus.read(regs.ID))
    bench.tone()
    cap.tone(an.measure(256), bench.lab101())
    bench.two_tones()
    cap.two_tones(an.measure(256), PAIR)
    bench.quiet()
    cap.floor(an.measure(1), an.measure(256), known_spurs_mhz=bench.known_spurs)
    if soak_s is None:
        cap.soak(*an.core.soak(acceptance.SOAK_S))
    else:                                       # the model does not run in real time: say so, do not wait
        runs, _, status = an.core.soak(soak_s, avg_log2=0)
        cap.info["soak"] = {"runs": runs, "seconds": acceptance.SOAK_S, "status": status,
                            "note": f"test 6 is simulated: {runs} runs of the model stand in for 60 s"}
    return cap


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--fake", action="store_true")
    where.add_argument("--board", action="store_true")
    ap.add_argument("--fault", choices=fake_core.FAULTS)
    ap.add_argument("--lab101", type=float, help="dBFS that course 101 module 8 measured for this tone")
    ap.add_argument("--out", type=Path, default=HERE / "build" / "capture")
    a = ap.parse_args(argv)
    if a.board and a.lab101 is None:
        ap.error("--board needs --lab101, or test 2 has nothing to compare with")
    try:
        bench = BoardBench(a.lab101) if a.board else FakeBench(a.fault)
        cap = collect(bench, None if a.board else 0.2)
    except TimeoutError as e:
        print(f"no measurement: {e}")
        return 1
    cap.save(a.out)
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    for line in [cap.info["soak"].get("note"), *bench.an.health()]:
        if line:
            print(line)
    return 0 if all(v.passed for v in verdicts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
