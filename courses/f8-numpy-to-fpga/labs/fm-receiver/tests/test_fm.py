# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 9: each block of the FM receiver against the golden model, then the chain.

Run one block at a time while you write it:  make test BLOCK=fir
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import golden as g  # noqa: E402
import scene  # noqa: E402

RAIL = 2**15


def table(name: str) -> str:
    return f'"{LAB / "tables" / name}.hex"'


def block_cases() -> dict[str, dict]:
    """Inputs for each block: a stretch of the real chain, then the corners."""
    rng = np.random.default_rng(2)
    chain = g.receive(*scene.make(0.004))
    corner = np.array([0, 1, -1, RAIL - 1, -RAIL])
    ci, cq = (v.ravel() for v in np.meshgrid(corner, corner))
    cases = {}

    i, q = np.r_[ci, chain["i"][:800]], np.r_[cq, chain["q"][:800]]
    mi, mq = g.mixer(i, q)
    cases["mixer"] = dict(top="fm_mixer", sources=["fm_mixer"], parameters={"SINE_FILE": table("sine")},
                          inputs={"s_i": i, "s_q": q}, outputs={"m_i": mi, "m_q": mq}, clocks_per_sample=[2, 6])

    loud = np.where(g.H_CHAN[::-1] >= 0, RAIL - 1, -RAIL)
    x = np.r_[chain["mix_i"][:640], loud, -loud - 1, rng.integers(-RAIL, RAIL, size=512)]
    cases["fir"] = dict(top="fir_decim", sources=["fir_decim"], parameters={"N": 128, "R": 8, "SHIFT": g.CHAN_SHIFT, "TAPS_FILE": table("chan")},
                        inputs={"s_data": x}, outputs={"m_data": g.fir_decim(x, g.H_CHAN, 8, g.CHAN_SHIFT)}, clocks_per_sample=[16, 19])
    x = np.r_[chain["disc"][:700], rng.integers(-RAIL, RAIL, size=100)]
    cases["fir-audio"] = dict(top="fir_decim", sources=["fir_decim"], parameters={"N": 256, "R": 5, "SHIFT": g.AUDIO_SHIFT, "TAPS_FILE": table("audio")},
                              inputs={"s_data": x}, outputs={"m_data": g.fir_decim(x, g.H_AUDIO, 5, g.AUDIO_SHIFT)}, clocks_per_sample=[52, 56])

    i, q = np.r_[ci, chain["chan_i"], rng.integers(-RAIL, RAIL, size=200)], np.r_[cq, chain["chan_q"], rng.integers(-RAIL, RAIL, size=200)]
    cases["disc"] = dict(top="fm_discriminator", sources=["fm_discriminator"], parameters={},
                         inputs={"s_i": i, "s_q": q}, outputs={"m_data": g.discriminator(i, q)}, clocks_per_sample=[20, 24])

    x = np.r_[np.full(40, RAIL - 1), np.full(40, -RAIL), np.full(40, 3), chain["wide"], rng.integers(-RAIL, RAIL, size=200)]
    cases["deemph"] = dict(top="deemphasis", sources=["deemphasis"], parameters={},
                           inputs={"s_data": x}, outputs={"m_data": g.deemphasis(x)}, clocks_per_sample=[3, 7])
    return cases


CHAIN = ["fm_mixer", "fir_decim", "fm_discriminator", "deemphasis", "fm_rx"]


def chain_case(seconds: float, clocks: list[int], overrun: int = 0) -> dict:
    i, q = scene.make(seconds)
    return dict(top="fm_rx", sources=CHAIN, parameters={"SINE_FILE": table("sine"), "CHAN_FILE": table("chan"), "AUDIO_FILE": table("audio")},
                inputs={"s_i": i, "s_q": q}, outputs={"m_audio": g.receive(i, q)["audio"]}, clocks_per_sample=clocks, overrun=overrun)


def simulate(name: str, case: dict, hdl: str, capture: Path | None = None) -> None:
    data = {k: case.get(k, 0) for k in ("clocks_per_sample", "overrun")}
    data |= {side: {port: [int(a) for a in v] for port, v in case[side].items()} for side in ("inputs", "outputs")}
    path = LAB / "build" / f"case-{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    ext = "sv" if hdl == "sv" else "vhd"
    parameters = {k: v.strip('"') if hdl == "vhdl" and isinstance(v, str) else v for k, v in case["parameters"].items()}
    env = {"CASE": str(path)} | ({"CAPTURE": str(capture)} if capture else {})
    f8lab.run(LAB, hdl, case["top"], (["hex_pkg.vhd"] if hdl == "vhdl" else []) + [f"{s}.{ext}" for s in case["sources"]], "fm_bench", parameters=parameters, tag=name, extra_env=env)


only = os.environ.get("BLOCK", "")
BLOCKS = {k: v for k, v in block_cases().items() if k.startswith(only)}


@pytest.mark.parametrize("hdl", f8lab.hdls())
@pytest.mark.parametrize("name", BLOCKS)
def test_block(name, hdl):
    simulate(name, BLOCKS[name], hdl)


@pytest.mark.skipif(bool(only) and only != "chain", reason="BLOCK selects one block")
@pytest.mark.parametrize("hdl", f8lab.hdls())
def test_chain(hdl):
    # GHDL runs this design several times slower than Icarus, so it gets a shorter stretch.
    simulate("chain", chain_case(0.003 if hdl == "sv" else 0.0008, [16, 16]), hdl)


@pytest.mark.skipif(bool(only) and only != "chain", reason="BLOCK selects one block")
@pytest.mark.parametrize("hdl", f8lab.hdls())
def test_a_clock_that_is_too_slow_is_reported(hdl):
    simulate("too-slow", chain_case(0.0002, [15, 15], overrun=1), hdl)


def test_tables_are_fresh():
    for name, want in (("sine", g.SINE), ("chan", g.H_CHAN), ("audio", g.H_AUDIO)):
        assert f8lab.read_hex(LAB / "tables" / f"{name}.hex", 16) == [int(v) for v in want], f"run: python3 golden.py --tables ({name}.hex is stale)"


def test_golden_matches_floating_point():
    i, q = scene.make(0.04)
    got, ref = g.receive(i, q)["audio"][480:], g.receive_float(i, q)[480:]
    err = got - ref
    assert err.std() < 0.7 and abs(err.mean()) < 0.1, f"integers and floating point differ by {err.std():.2f} rms, mean {err.mean():.2f}"
