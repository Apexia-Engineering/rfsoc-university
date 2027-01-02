#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The Tier 1 capstone built from CASPER blocks: its registers, its host code, and a model of its
arithmetic, judged by the same six acceptance tests as every other flow.

    python3 casper_spectrum.py --simulate build/demo                          6 of 6
    python3 casper_spectrum.py --simulate build/demo --fault narrow-channels  one thing broken
    python3 casper_spectrum.py --list-faults
    python3 casper_spectrum.py --board 192.168.2.140 --out my-capture --lab101 -19.7

CasperSpectrum has the methods of capstone/model/regs.py, and returns powers in the capstone's
number format. So everything written for the other flows works on it. Needs NumPy, and the folders
capstone/ and courses/c101-first-light of this repository.
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "capstone" / "model"), str(Path(__file__).resolve().parents[1] / "spectrometer")]
import acceptance  # noqa: E402
import regs  # noqa: E402
import spectrometer as sp  # noqa: E402
import spectrum_model as model  # noqa: E402

# Two samples on each clock: CASPER's complex `fft` block does not take one.
DESIGN = sp.Design("capstone", 4915.2, 16, True, 4096, 2, 153.6, data_bits=24, pfb_coeff_bits=18,
                   bin_width=1.2, acc_frac=46, nco=1228.8)

# What sync_gen must be set to: 4096 points, 2 inputs, 4 taps, reorder_vec [2 2 11], scale 4096, acc_len 1.
# The 11 is the order of the FFT's last reordering (module 4). The 2^30 clocks of CASPER's tutorial design
# are not a multiple of 11, so they would be wrong here.
SYNC_CLOCKS = 4096 * 4 * 4096 * 22 // 2                 # 738,197,504: one sync every 4.8 s at 153.6 MHz

# Names in the Simulink model: what the register holds.
REGISTERS = {
    "spec_id": "read: the constant 0x53504543",
    "acc_len": "write: spectra to add up, 1 to 65536",
    "hold": "write: 1 keeps the last finished accumulation in the BRAMs",
    "cnt_rst": "write 1, then 0: clear the counters and sticky bits, line up again at the next sync",
    "sync_cnt": "read: sync pulses since cnt_rst",
    "acc_cnt": "read: accumulations written to the BRAMs since cnt_rst",
    "sticky": "read: bit 0 an FFT stage overflowed, bit 1 an input sample was at full scale",
    "q1": "2048 x 64-bit sums: channels 0, 2, 4 and so on, high word first",
    "q2": "2048 x 64-bit sums: channels 1, 3, 5 and so on, high word first",
}
FFT_OVERFLOW, CLIPPED = 1, 2
ADC_A = (2, 1)                                          # tile 226, second ADC


class CasperSpectrum:
    """Reads the CASPER design and speaks the capstone's language."""

    def __init__(self, fpga, rfdc=None, d: sp.Design = DESIGN):
        self.fpga, self.rfdc, self.d, self.acc_len = fpga, rfdc, d, 0
        self._old_fifo = set()
        got = fpga.read_uint("spec_id")
        if got != regs.ID_VALUE:
            raise RuntimeError(f"spec_id reads 0x{got:08X}, not 0x{regs.ID_VALUE:08X}")

    # ------------------------------------------------ the methods of regs.Spectrum
    def reset(self) -> None:
        self.fpga.write_int("cnt_rst", 1)
        self.fpga.write_int("cnt_rst", 0)
        self._old_fifo = self._fifo_flags()

    def start(self, avg_log2: int) -> None:
        if not 0 <= avg_log2 <= regs.AVG_LOG2_MAX:
            raise ValueError("avg_log2 is 0 to 16")
        self.acc_len = 1 << avg_log2
        self.fpga.write_int("hold", 0)
        self.fpga.write_int("acc_len", self.acc_len)
        self.reset()

    def wait(self, timeout_s: float = 30.0) -> None:
        """Until a clean accumulation is complete, and then hold it still. Clean means: begun after
        the sync. The one that was running at the sync is too long (module 7)."""
        s = sp.Spectrometer(self.fpga, self.d)
        s.acc_len = self.acc_len
        s.wait(timeout_s)
        self.fpga.write_int("hold", 1)
        # The logic looks at `hold` when an accumulation ends. One that ended just before is still
        # being copied into the BRAMs, so give it time to finish.
        time.sleep(2 * self.acc_len * self.d.nfft / self.d.fs * 1e-6 + 0.001)

    def power(self) -> np.ndarray:
        """Mean powers in the capstone's Q48.16 format, channel 0 first."""
        depth = self.d.channels // self.d.lanes
        lanes = [np.frombuffer(self.fpga.read(f"q{i + 1}", 8 * depth, 0), ">u8")
                 for i in range(self.d.lanes)]
        sums = np.stack(lanes, axis=1).ravel().astype(float)
        tone = sp.channel_gain(self.d) ** 2 * 2.0**self.d.acc_frac * self.acc_len   # 0 dBFS, here
        full = (2.0**model.DATA_FRAC * model.coherent_gain()) ** 2 * 2.0**model.AVG_FRAC  # and there
        return np.round(np.minimum(sums / tone * full, 2.0**63)).astype(np.uint64)

    def measure(self, avg_log2: int = 8, timeout_s: float = 30.0) -> np.ndarray:
        self.start(avg_log2)
        self.wait(timeout_s)
        return self.power()

    def status(self) -> int:
        """The capstone's STATUS word, put together from three places."""
        sticky = self.fpga.read_uint("sticky")
        word = regs.STATUS_DONE if self.fpga.read_uint("acc_cnt") else regs.STATUS_BUSY
        if sticky:
            word |= regs.STATUS_OVERFLOW
        if self._fifo_flags() - self._old_fifo:
            word |= regs.STATUS_GAP
        return word

    def soak(self, seconds: float = 60.0, avg_log2: int = 8) -> tuple[int, float, int]:
        """This design never stops. So let it run, and compare what it did with the clock.

        The FIFO flags stay up once they are up. A flag that is up before the run cannot show a gap
        during the run, so then there is no test, and this says so instead of passing."""
        self.start(avg_log2)
        if self._old_fifo:
            raise RuntimeError(f"{', '.join(sorted(self._old_fifo))} was set before the run, so this run could not "
                               "show a gap. Load the design again with the clocks running, and look at the flags first")
        self.wait()
        self.fpga.write_int("hold", 0)
        first, begin = self.fpga.read_uint("acc_cnt"), time.monotonic()
        time.sleep(seconds)
        runs, took = self.fpga.read_uint("acc_cnt") - first, time.monotonic() - begin
        return runs, took, self.status()

    def _fifo_flags(self) -> set:
        """Overflow and underflow of the FIFO between the converter and the logic."""
        if self.rfdc is None:
            return set()
        flags = self.rfdc.get_intr_status(*ADC_A, self.rfdc.ADC_TILE)
        return {k for k, on in flags.items() if on and k.startswith("IXR_FIFOUSRDAT_")}


# ------------------------------------------------------------------- without a board
FAULTS = {
    "narrow-channels": "the filter bank's bin width scaling left at 1",
    "short-accumulator": "the accumulator keeps 34 fraction bits, as in CASPER's tutorial",
    "no-shift": "the FFT's shift register left at 0",
    "iq-swapped": "the munge block puts Q where I belongs",
    "words-swapped": "the host unpacks the low 32-bit word first",
    "sum-not-mean": "the host forgets to divide by acc_len",
    "fifo": "the converter's FIFO ran over once",
}


class SimBoard:
    """The registers above, filled by the fixed-point model from the capstone's simulated samples."""

    def __init__(self, d: sp.Design = DESIGN, fault: str | None = None):
        if fault == "narrow-channels":
            d = replace(d, bin_width=1.0)
        if fault == "short-accumulator":
            d = replace(d, acc_frac=34)
        self.d, self.fault, self.tones, self.seed = d, fault, [], 1
        self.reg = {"spec_id": regs.ID_VALUE, "acc_len": 1, "hold": 0, "cnt_rst": 0, "acc_cnt": 0,
                    "sync_cnt": 0, "sticky": 0}
        self.to_come = 0
        self.sums = np.zeros(d.channels, dtype=np.uint64)

    def read_uint(self, name: str) -> int:
        value = self.reg[name]
        if name == "acc_cnt" and self.to_come:              # time passes when somebody looks
            self.to_come -= 1
            self.reg["acc_cnt"] += 1
        return value

    def write_int(self, name: str, value: int) -> None:
        if name in ("spec_id", "acc_cnt", "sync_cnt", "sticky"):
            raise RuntimeError(f"{name} is read-only")
        falling = name == "cnt_rst" and self.reg[name] == 1 and value == 0
        self.reg[name] = int(value)
        if falling:
            self.reg["acc_cnt"] = self.reg["sticky"] = 0
            self.reg["sync_cnt"], self.to_come = 1, 3
            self._run()

    def read(self, name: str, size: int, offset: int = 0) -> bytes:
        lane = self.sums[int(name[1:]) - 1::self.d.lanes]
        raw = lane.astype(">u8").tobytes()
        if self.fault == "words-swapped":
            raw = np.frombuffer(raw, ">u4").reshape(-1, 2)[:, ::-1].tobytes()
        return raw[offset:offset + size]

    def _run(self) -> None:
        d, n = self.d, self.reg["acc_len"]
        i, q = model.simulate(self.tones, (n + d.taps - 1) * d.nfft, seed=self.seed)
        x = q + 1j * i if self.fault == "iq-swapped" else i + 1j * q
        power, overflow = sp.spectra(d, x, shift=0 if self.fault == "no-shift" else -1)
        self.sums = sp.accumulate(d, power)
        clipped = bool((np.abs(x.real) >= 0x7FFC).any() or (np.abs(x.imag) >= 0x7FFC).any())
        self.reg["sticky"] |= FFT_OVERFLOW * overflow | CLIPPED * clipped


class SimRfdc:
    ADC_TILE = 0

    def __init__(self):
        self.over = False

    def get_intr_status(self, tile, adc, kind):
        return {"IXR_FIFOUSRDAT_OF_MASK": self.over, "IXR_FIFOUSRDAT_UF_MASK": False}


def simulate(fault: str | None = None, amp: float = 0.25, averages: int = 8) -> acceptance.Capture:
    """The six tests' data from the model. The levels are the golden model's, not a converter's.
    `averages` is the exponent for the averaged floor, 8 in the real test."""
    if fault is not None and fault not in FAULTS:
        raise ValueError(f"unknown fault {fault}: {', '.join(FAULTS)}")
    board, rfdc = SimBoard(fault=fault), SimRfdc()
    spec = CasperSpectrum(board, rfdc, board.d)
    cap = acceptance.Capture(flow="c150-casper" + (f", fault: {fault}" if fault else ""), source="simulated")

    def take(tones, k, seed):
        board.tones, board.seed = tones, seed
        p = spec.measure(k)
        return p << np.uint64(k) if fault == "sum-not-mean" else p

    f, split = acceptance.TONE_MHZ, acceptance.SPLIT_MHZ
    pair = (f - split / 2, f + split / 2)
    cap.identity(board.read_uint("spec_id"))
    cap.tone(take([(f, amp)], 4, 1), acceptance.lab_101_level(f, amp))
    cap.two_tones(take([(p, amp / 2) for p in pair], 4, 2), pair)
    cap.floor(take([], 0, 3), take([], averages, 4))
    board.reg["acc_len"] = 1
    spec.reset()
    spec.wait()
    rfdc.over = fault == "fifo"
    cap.soak(int(60 / (256 * model.NFFT / model.FS * 1e-6)), 60.0, spec.status())
    return cap


# ---------------------------------------------------------------------- with a board
def collect(host: str, lab101: float) -> acceptance.Capture:
    """Walk through the tests on a real board. Not yet run on one."""
    import casperfpga
    fpga = casperfpga.CasperFpga(host)
    fpga.get_system_information()
    spec = CasperSpectrum(fpga, fpga.adcs["rfdc"])
    cap = acceptance.Capture(flow="c150-casper")
    cap.identity(fpga.read_uint("spec_id"))
    input("1300 MHz from DAC_A at gain 0.25 into ADC_A, then Enter ")
    cap.tone(spec.measure(8), lab101)
    input("1299.85 and 1300.15 MHz through a combiner into ADC_A, then Enter ")
    cap.two_tones(spec.measure(8), (1299.85, 1300.15))
    input("Transmitters off, a 50 ohm terminator on ADC_A, then Enter ")
    cap.floor(spec.measure(0), spec.measure(8), known_spurs_mhz=(1228.8,))
    print("60 seconds without touching anything")
    try:
        cap.soak(*spec.soak(60.5))
    except RuntimeError as why:                         # keep the other five tests, and report this one as missing
        print(f"test 6 not run: {why}")
    return cap


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--simulate", type=Path, metavar="FOLDER", help="make the data with the model")
    ap.add_argument("--fault", choices=FAULTS, help="with --simulate: break one thing")
    ap.add_argument("--list-faults", action="store_true")
    ap.add_argument("--board", metavar="HOST")
    ap.add_argument("--out", type=Path, default=Path("my-capture"), help="with --board: where to save")
    ap.add_argument("--lab101", type=float, help="with --board: dBFS that the 101 module 8 lab read")
    a = ap.parse_args(argv)
    if a.list_faults:
        for name, what in FAULTS.items():
            print(f"{name:19}{what}")
        return 0
    if a.simulate:
        folder = simulate(a.fault).save(a.simulate)
    elif a.board and a.lab101 is not None:
        folder = collect(a.board, a.lab101).save(a.out)
    else:
        ap.error("--simulate FOLDER, or --board HOST with --lab101")
    cap = acceptance.Capture.load(folder)
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    return 0 if all(v.passed for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
