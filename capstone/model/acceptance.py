#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The six acceptance tests of the Tier 1 capstone, run on captured data from any flow.

    python3 acceptance.py my-capture/                 judge a capture folder
    python3 acceptance.py --simulate demo/            write a folder from the golden model, then judge it
    python3 acceptance.py --simulate demo/ --fault iq-swapped     the same with one thing broken
    python3 acceptance.py --list-faults

A capture folder holds capture.json and one file per spectrum: the 32768 bytes of the power
window as they are in memory, 4096 little-endian 64-bit words, bin 0 first. Capture, below,
writes one from Python. From C, fwrite the window and write the JSON by hand.

The exit status is 0 only if all six pass. Needs NumPy. --simulate also needs the 101 labs,
which are in the same repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regs  # noqa: E402
import spectrum_model as model  # noqa: E402

LABS_101 = Path(__file__).resolve().parents[2] / "courses" / "c101-first-light" / "labs"

TONE_MHZ = 1300.0
TONE_LEVEL_DB = 1.0                 # test 2: allowed difference from the 101 lab
SPLIT_MHZ = 0.300                   # test 3: spacing of the two tones
DIP_DB = 10.0
SCATTER_CUT = 16.0                  # test 4: sqrt(256)
SCATTER_TOLERANCE = 0.15
MEAN_SHIFT_DB = 0.5
FLAT_DB = 3.0                       # test 5
LINE_DB = 3.0                       # a bin this far above its neighbours' median is a line, not noise
LINE_GUARD = 3                      # bins either side of a known spur that belong to it
SOAK_S = 60.0                       # test 6


@dataclass
class Verdict:
    number: int
    name: str
    passed: bool | None             # None: the data is not in the folder
    detail: str

    def __post_init__(self) -> None:
        if self.passed is not None:
            self.passed = bool(self.passed)         # a NumPy bool is not `True`

    def __str__(self) -> str:
        word = {True: "PASS", False: "FAIL", None: "MISSING"}[self.passed]
        return f"{word:8}{self.number}. {self.name}: {self.detail}"


# ------------------------------------------------------------------- the capture folder
class Capture:
    """Everything the tests need, in memory and on disk."""

    def __init__(self, flow: str = "", source: str = "board", fs_mhz: float = model.FS,
                 nco_mhz: float = model.NCO):
        self.info: dict = {"flow": flow, "source": source, "fs_mhz": fs_mhz, "nco_mhz": nco_mhz}
        self.power: dict[str, np.ndarray] = {}

    def _keep(self, name: str, power) -> None:
        p = np.asarray(power, dtype=np.uint64)
        if p.shape != (model.NFFT,):
            raise ValueError(f"{name}: {p.shape} words, expected {model.NFFT}")
        self.power[name] = p

    def identity(self, value: int) -> None:
        self.info["id"] = f"0x{value:08X}"

    def tone(self, power, lab_101_dbfs: float, mhz: float = TONE_MHZ) -> None:
        """A tone, and the level `measure.py --board --tone 1300 --gain 0.25` read for it."""
        self._keep("tone", power)
        self.info["tone"] = {"mhz": mhz, "lab_101_dbfs": lab_101_dbfs}

    def two_tones(self, power, mhz: tuple[float, float]) -> None:
        self._keep("two_tones", power)
        self.info["two_tones"] = {"mhz": list(mhz)}

    def floor(self, one_frame, frames_256, known_spurs_mhz: tuple[float, ...] = ()) -> None:
        """The input terminated in 50 ohms, with AVG_LOG2 = 0 and with AVG_LOG2 = 8."""
        self._keep("floor_1", one_frame)
        self._keep("floor_256", frames_256)
        self.info["floor"] = {"known_spurs_mhz": list(known_spurs_mhz)}

    def soak(self, runs: int, seconds: float, status: int) -> None:
        """What Spectrum.soak() returns."""
        self.info["soak"] = {"runs": runs, "seconds": round(seconds, 2), "status": status}

    def save(self, folder) -> Path:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for name, p in self.power.items():
            p.astype("<u8").tofile(folder / f"{name}.u64")
        (folder / "capture.json").write_text(json.dumps(self.info, indent=2) + "\n", encoding="utf-8")
        return folder

    @classmethod
    def load(cls, folder) -> "Capture":
        folder = Path(folder)
        cap = cls()
        cap.info = json.loads((folder / "capture.json").read_text(encoding="utf-8"))
        for name in ("tone", "two_tones", "floor_1", "floor_256"):
            path = folder / f"{name}.u64"
            if path.exists():
                cap._keep(name, np.fromfile(path, dtype="<u8"))
        return cap

    def spectrum(self, name: str) -> model.Spectrum:
        return model.spectrum(self.power[name], self.info["fs_mhz"], self.info["nco_mhz"])


# ------------------------------------------------------------------------- the tests
def test_id(cap: Capture) -> Verdict:
    name = "ID"
    if "id" not in cap.info:
        return Verdict(1, name, None, "no id in capture.json")
    got = int(str(cap.info["id"]), 0)
    return Verdict(1, name, got == regs.ID_VALUE, f"reads 0x{got:08X}")


def _peak_near(s: model.Spectrum, mhz: float, reach: int = 1) -> tuple[int, float]:
    """(index, level) of the strongest bin within `reach` bins of a frequency."""
    k = int(np.argmin(np.abs(s.mhz - mhz)))
    lo = max(k - reach, 0)
    k = lo + int(np.argmax(s.dbfs[lo:k + reach + 1]))
    return k, float(s.dbfs[k])


def test_tone(cap: Capture) -> Verdict:
    name = "Tone"
    if "tone" not in cap.power:
        return Verdict(2, name, None, "no tone.u64")
    s, want = cap.spectrum("tone"), cap.info["tone"]
    f, level = s.peak()
    bin_mhz = s.fs / len(s.mhz)
    off_khz = (f - want["mhz"]) * 1000
    diff = level - want["lab_101_dbfs"]
    ok = abs(off_khz) <= bin_mhz * 1000 and abs(diff) <= TONE_LEVEL_DB
    return Verdict(2, name, ok, f"peak at {f:.3f} MHz, {off_khz:+.0f} kHz from {want['mhz']:.3f}; "
                   f"{level:.2f} dBFS, {diff:+.2f} dB from the 101 lab")


def test_resolution(cap: Capture) -> Verdict:
    name = "Resolution"
    if "two_tones" not in cap.power:
        return Verdict(3, name, None, "no two_tones.u64")
    s = cap.spectrum("two_tones")
    (k1, a1), (k2, a2) = (_peak_near(s, f) for f in sorted(cap.info["two_tones"]["mhz"]))
    if k2 - k1 < 2:
        return Verdict(3, name, False, "the two tones fall into one peak")
    dip = min(a1, a2) - float(s.dbfs[k1 + 1:k2].min())
    strongest = max(s.peak()[1] - max(a1, a2), 0.0)
    ok = dip >= DIP_DB and strongest == 0.0
    note = "" if strongest == 0.0 else f"; the strongest line is elsewhere, at {s.peak()[0]:.3f} MHz"
    return Verdict(3, name, ok, f"peaks at {s.mhz[k1]:.3f} and {s.mhz[k2]:.3f} MHz, {a1:.1f} and "
                   f"{a2:.1f} dBFS, with a {dip:.1f} dB dip between them{note}")


def _local_median(p: np.ndarray, half: int = 16) -> np.ndarray:
    padded = np.pad(p, half, mode="reflect")
    return np.median(np.lib.stride_tricks.sliding_window_view(padded, 2 * half + 1), axis=1)


def _noise_bins(cap: Capture) -> tuple[model.Spectrum, np.ndarray, np.ndarray, np.ndarray, list]:
    """Passband bins that hold noise only: (spectrum, mask, linear power, local median, unknown lines)."""
    s = cap.spectrum("floor_256")
    p = 10 ** (s.dbfs / 10)
    inside = np.flatnonzero(s.passband)
    med = np.full(len(p), np.nan)
    med[inside] = _local_median(p[inside])
    step = s.fs / len(p)
    known = np.zeros(len(p), dtype=bool)
    for f in cap.info.get("floor", {}).get("known_spurs_mhz", []):
        known |= np.abs(s.mhz - f) <= (LINE_GUARD + 0.5) * step
    with np.errstate(invalid="ignore", divide="ignore"):
        line = s.passband & (p > med * 10 ** (LINE_DB / 10))
        above = 10 * np.log10(p / med)
    unknown = [(float(s.mhz[k]), float(above[k])) for k in np.flatnonzero(line & ~known)]
    near = np.convolve(line, np.ones(2 * LINE_GUARD + 1), "same") > 0
    return s, s.passband & ~known & ~near, p, med, unknown


def test_averaging(cap: Capture) -> Verdict:
    name = "Averaging"
    if not {"floor_1", "floor_256"} <= cap.power.keys():
        return Verdict(4, name, None, "needs floor_1.u64 and floor_256.u64")
    _, use, p256, med, _ = _noise_bins(cap)
    p1 = 10 ** (cap.spectrum("floor_1").dbfs / 10)
    if not use.any() or not (med[use] > 0).all() or not p1[use].any():
        return Verdict(4, name, False, "the floor reads zero: that is not a noise floor")
    # Divide by the local level first, so a slope in the floor does not count as scatter.
    a, b = p1[use] / med[use], p256[use] / med[use]
    cut = (a.std() / a.mean()) / (b.std() / b.mean())
    shift = 10 * np.log10(a.mean() / b.mean())
    ok = abs(cut / SCATTER_CUT - 1) <= SCATTER_TOLERANCE and abs(shift) <= MEAN_SHIFT_DB
    # A quiet floor leaves a few bins of one frame at exactly zero, which has no value in dB.
    db = [float((10 * np.log10(v[v > 0])).std()) for v in (a, b)]
    return Verdict(4, name, ok, f"scatter {db[0]:.2f} dB with 1 frame, {db[1]:.3f} dB with 256: "
                   f"{cut:.1f} times less in linear power; "
                   f"the mean floor moved {-shift:+.2f} dB")


def test_floor(cap: Capture) -> Verdict:
    name = "Floor"
    if "floor_256" not in cap.power:
        return Verdict(5, name, None, "no floor_256.u64")
    s, use, _, med, unknown = _noise_bins(cap)
    if not use.any() or not (med[use] > 0).all():
        return Verdict(5, name, False, "the floor reads zero: that is not a noise floor")
    level = 10 * np.log10(med[use])
    spread = float(level.max() - level.min())
    ok = spread <= FLAT_DB and not unknown
    note = ""
    if unknown:
        f, up = max(unknown, key=lambda u: u[1])
        note = (f"; {len(unknown)} bins stand out, the largest at {f:.3f} MHz, {up:.1f} dB above the floor. "
                "Find out what it is, then list it in known_spurs_mhz")
    return Verdict(5, name, ok, f"median {np.median(level):.1f} dBFS per bin, {spread:.2f} dB from lowest "
                   f"to highest over {s.mhz[use].min():.1f} to {s.mhz[use].max():.1f} MHz{note}")


def test_no_gaps(cap: Capture) -> Verdict:
    name = "No gaps"
    if "soak" not in cap.info:
        return Verdict(6, name, None, "no soak in capture.json")
    k = cap.info["soak"]
    status, seconds, runs = int(k["status"]), float(k["seconds"]), int(k["runs"])
    gap, over = bool(status & regs.STATUS_GAP), bool(status & regs.STATUS_OVERFLOW)
    ok = not gap and seconds >= SOAK_S and runs > 0
    note = " (bit 2 is set too: an input sample hit full scale)" if over else ""
    return Verdict(6, name, ok, f"{runs} runs in {seconds:.1f} s, STATUS {status:04b}: "
                   f"{'an input gap was seen' if gap else 'no gap seen'}{note}")


TESTS = [test_id, test_tone, test_resolution, test_averaging, test_floor, test_no_gaps]


def judge(cap: Capture) -> list[Verdict]:
    return [t(cap) for t in TESTS]


def report(cap: Capture, verdicts: list[Verdict]) -> str:
    head = f"flow {cap.info.get('flow') or '(not named)'}, source: {cap.info.get('source', 'unknown')}"
    passed = sum(v.passed is True for v in verdicts)
    return "\n".join([head, *map(str, verdicts), f"{passed} of {len(verdicts)} passed"])


# --------------------------------------------------------------------- simulated captures
FAULTS = {
    "iq-swapped": "I and Q exchanged on the way in, so the spectrum is mirrored about the NCO",
    "bit-reversed": "the FFT's output stored in the order it arrives",
    "no-window": "samples go into the FFT unweighted",
    "sum-not-mean": "the power window holds the sum of the frames, not their mean",
    "same-frame": "one frame added up 2^k times instead of 2^k different frames",
    "words-swapped": "the high 32-bit word read before the low one",
    "gaps": "the clock runs faster than the samples arrive",
}


def lab_101_level(rf: float, amp: float) -> float:
    """What labs/measure of course 101 reads for a simulated tone of this size."""
    sys.path.insert(0, str(LABS_101 / "measure"))
    import measure as lab
    return lab.analyze(lab.simulate(rf, amp=amp, harmonics_dbc={}, spur=None), rf).tone_dbfs


def _run(tones, avg_log2: int, seed: int, fault: str | None) -> np.ndarray:
    """One run of the golden model on simulated samples, with the fault put in."""
    n, frames = model.NFFT, 1 << avg_log2
    i, q = model.simulate(tones, n * (1 if fault == "same-frame" else frames), seed=seed)
    if fault == "iq-swapped":
        i, q = q, i
    if fault == "same-frame":
        i, q = np.tile(i, frames), np.tile(q, frames)
    if fault == "no-window":
        avg = np.zeros(n, dtype=np.uint64)
        for f in range(frames):
            part = slice(f * n, (f + 1) * n)
            x = [v[part].reshape(1, n) << (model.DATA_FRAC - model.SAMPLE_FRAC) for v in (i, q)]
            avg += model.power(*model.fft_fixed(*x))[0].astype(np.uint64) << np.uint64(16 - avg_log2)
    else:
        avg = model.measure(i, q, avg_log2)
    if fault == "bit-reversed":
        avg = avg[model.bit_reverse(n)]
    if fault == "sum-not-mean":
        avg = avg << np.uint64(avg_log2)
    if fault == "words-swapped":
        avg = (avg << np.uint64(32)) | (avg >> np.uint64(32))
    return avg


def simulate(fault: str | None = None, amp: float = 0.25) -> Capture:
    """A capture made by the golden model from simulated samples. Levels are made up, not measured."""
    if fault is not None and fault not in FAULTS:
        raise ValueError(f"unknown fault {fault}: {', '.join(FAULTS)}")
    cap = Capture(flow="golden model" + (f", fault: {fault}" if fault else ""), source="simulated")
    cap.identity(regs.ID_VALUE)
    cap.tone(_run([(TONE_MHZ, amp)], 4, 1, fault), lab_101_level(TONE_MHZ, amp))
    pair = (TONE_MHZ - SPLIT_MHZ / 2, TONE_MHZ + SPLIT_MHZ / 2)
    cap.two_tones(_run([(f, amp / 2) for f in pair], 4, 2, fault), pair)
    cap.floor(_run([], 0, 3, fault), _run([], 8, 4, fault))
    frame_s = model.NFFT / model.FS * 1e-6
    status = regs.STATUS_DONE | (regs.STATUS_GAP if fault == "gaps" else 0)
    cap.soak(int(SOAK_S / (256 * frame_s)), SOAK_S, status)
    return cap


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?", type=Path, help="the capture folder")
    ap.add_argument("--simulate", action="store_true", help="first fill the folder from the golden model")
    ap.add_argument("--fault", choices=FAULTS, help="with --simulate: break one thing on purpose")
    ap.add_argument("--list-faults", action="store_true")
    args = ap.parse_args(argv)
    if args.list_faults:
        for name, what in FAULTS.items():
            print(f"{name:15}{what}")
        return 0
    if args.folder is None:
        ap.error("name a capture folder")
    if args.fault and not args.simulate:
        ap.error("--fault only works with --simulate")
    if args.simulate:
        simulate(args.fault).save(args.folder)
    try:
        cap = Capture.load(args.folder)
    except FileNotFoundError as e:
        print(f"no capture there: {e.filename}")
        return 2
    verdicts = judge(cap)
    print(report(cap, verdicts))
    return 0 if all(v.passed for v in verdicts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
