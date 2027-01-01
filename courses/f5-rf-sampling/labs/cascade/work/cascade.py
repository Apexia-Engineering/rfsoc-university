#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A receiver budget from the antenna connector to the RF-ADC, as in F5 module 8.

Five functions are yours to write. Run `make test` until they pass.

    python3 cascade.py                    the worked chain in chain.json
    python3 cascade.py --dsa 10           the same with the RF-ADC's attenuator at 10 dB
    python3 cascade.py --bypass LNA       the same with a stage taken out
    python3 cascade.py my-chain.json

Powers in dBm, gains in dB, referred to the input of each stage. Pure Python.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

KT_DBM_HZ = -173.98         # noise density of a matched source at 290 K: 10 log10(k T / 1 mW)
CHAIN = Path(__file__).resolve().parents[1] / "chain.json"


@dataclass(frozen=True)
class Stage:
    name: str
    gain_db: float
    nf_db: float
    iip3_dbm: float = math.inf      # a passive part is as good as linear


def lin(x_db: float) -> float:
    return 10 ** (x_db / 10)


def dbv(x: float) -> float:
    return 10 * math.log10(x)


def adc_noise_figure(full_scale_dbm: float, nsd_dbfs_hz: float) -> float:
    """Noise figure of a converter: how far its noise density sits above a matched source's."""
    # Put the converter floor in dBm/Hz first.
    raise NotImplementedError("adc_noise_figure")


def friis(stages: list[Stage]) -> float:
    """Noise figure of the whole chain in dB. Each stage's own noise counts less, divided by all
    the gain in front of it."""
    # Work in plain ratios, not dB: lin() and dbv() convert. Keep a running gain.
    raise NotImplementedError("friis")


def cascade_iip3(stages: list[Stage]) -> float:
    """Input IP3 of the whole chain in dBm, worst case: every stage's IM3 adds in phase.

    Each stage's IP3 is moved to the input by taking off the gain in front of it. Then the
    inverses add, so the lowest one wins."""
    # Keep a running gain in dB. A stage with an infinite IP3 adds nothing.
    # A chain of passive parts has no IP3: return math.inf.
    raise NotImplementedError("cascade_iip3")


def im3_dbc(level_dbm: float, iip3_dbm: float) -> float:
    """IM3 of two equal tones at `level_dbm` each. It falls 2 dB in dBc for each dB the tones fall."""
    # At level = IP3 the product would equal the tone, 0 dBc.
    raise NotImplementedError("im3_dbc")


def sensitivity_dbm(nf_db: float, bandwidth_hz: float, snr_db: float) -> float:
    """The weakest signal, in dBm, that still has `snr_db` in that bandwidth."""
    # Start from the noise density of a matched source and add what raises it.
    raise NotImplementedError("sensitivity_dbm")


def load(path: Path = CHAIN, dsa_db: float | None = None, bypass: str | None = None) -> tuple[list[Stage], dict]:
    """The analog stages plus the RF-ADC as the last one, and the RF-ADC's own numbers."""
    data = json.loads(path.read_text(encoding="utf-8"))
    stages = [Stage(s["name"], s["gain_db"], s["nf_db"], s.get("iip3_dbm", math.inf))
              for s in data["stages"] if s["name"] != bypass]
    adc = dict(data["adc"])
    adc["dsa_db"] = adc.get("dsa_db", 0) if dsa_db is None else dsa_db
    if adc["dsa_db"]:
        stages.append(Stage("DSA", -adc["dsa_db"], adc["dsa_db"]))
    stages.append(Stage("RF-ADC", 0.0, adc_noise_figure(adc["full_scale_dbm"], adc["nsd_dbfs_hz"]),
                        adc["full_scale_dbm"] + adc["iip3_dbfs"]))
    return stages, adc


def summary(stages: list[Stage], adc: dict) -> dict[str, float]:
    analog = stages[:-1]
    gain = sum(s.gain_db for s in analog)
    nf = friis(stages)
    floor_in = KT_DBM_HZ + friis(analog) + gain         # the front end's noise density at the RF-ADC
    own = adc["full_scale_dbm"] + adc["nsd_dbfs_hz"]
    return {"gain_db": gain, "nf_db": nf, "iip3_dbm": cascade_iip3(stages),
            "full_scale_in_dbm": adc["full_scale_dbm"] - gain,
            "noise_rise_db": dbv(lin(floor_in) + lin(own)) - own}


def report(stages: list[Stage], adc: dict) -> str:
    out = ["stage             gain     NF    IIP3    gain so far   NF so far"]
    for i, s in enumerate(stages):
        ip3 = f"{s.iip3_dbm:6.1f}" if math.isfinite(s.iip3_dbm) else "     -"
        out.append(f"{s.name:<15} {s.gain_db:6.1f} {s.nf_db:6.1f}  {ip3}   {sum(x.gain_db for x in stages[:i + 1]):11.1f} "
                   f"{friis(stages[:i + 1]):11.2f}")
    r = summary(stages, adc)
    out += [f"whole receiver: NF {r['nf_db']:.2f} dB, input IP3 {r['iip3_dbm']:.1f} dBm",
            f"full scale at the connector: {r['full_scale_in_dbm']:.1f} dBm",
            f"RF-ADC floor rises {r['noise_rise_db']:.1f} dB when the front end is connected",
            f"weakest signal with 10 dB SNR in 1 MHz: {sensitivity_dbm(r['nf_db'], 1e6, 10):.1f} dBm"]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("chain", nargs="?", type=Path, default=CHAIN)
    ap.add_argument("--dsa", type=float, help="the RF-ADC's attenuator setting, 0 to 27 dB")
    ap.add_argument("--bypass", metavar="STAGE", help="leave a stage out, by name")
    args = ap.parse_args(argv)
    print(report(*load(args.chain, args.dsa, args.bypass)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
