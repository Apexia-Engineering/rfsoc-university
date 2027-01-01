#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check every timing puzzle (courses/**/*.wave.json).

    python3 tools/check_waves.py           structure, then HDL, then rules
    python3 tools/check_waves.py --no-hdl  structure and rules only (needs Node 22)
    python3 tools/check_waves.py --no-rules structure and HDL only (needs GHDL, Icarus)

Structure: ids unique, array lengths match `cycles`, every graded lane has an answer.

HDL: a puzzle with a `verify` block names the real HDL behind its answer. This
script writes a testbench from the puzzle's given inputs, runs it on GHDL (VHDL
sources) and Icarus Verilog (Verilog sources), samples each output once per
cycle and compares with the puzzle's answer. A puzzle can never teach a timing
that the simulators disagree with.

Rules: puzzles graded by rules (AXI4-Stream) must accept their own example and
reject their starting drawing. That check runs the site's own TypeScript model
with Node, so the page and CI grade the same way.

Timing convention, shared with the site: cycle k runs from rising edge k to
rising edge k+1. Inputs change just after the edge that starts their cycle.
Outputs are sampled just before the edge that ends their cycle. Cycle 0 has no
edge before it, so registered outputs there are unknown and left ungraded.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERIOD_NS = 10


def puzzles() -> list[Path]:
    return sorted(ROOT.glob("courses/**/*.wave.json"))


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- structure
def check_structure(paths: list[Path]) -> list[str]:
    errs: list[str] = []
    seen: dict[str, Path] = {}
    for path in paths:
        rel = path.relative_to(ROOT)
        p = load(path)
        pid = p.get("id")
        if not pid:
            errs.append(f"{rel}: missing id")
            continue
        if pid in seen:
            errs.append(f"{rel}: id {pid} also used in {seen[pid].relative_to(ROOT)}")
        seen[pid] = path
        n = p.get("cycles")
        if not isinstance(n, int) or n < 2:
            errs.append(f"{rel}: cycles must be an integer of at least 2")
            continue
        names = [s.get("name") for s in p.get("signals", [])]
        if len(set(names)) != len(names):
            errs.append(f"{rel}: signal names repeat")
        graded = False
        for s in p.get("signals", []):
            for key in ("given", "answer", "start"):
                if key in s and len(s[key]) != n:
                    errs.append(f"{rel}: {s['name']}.{key} has {len(s[key])} values, cycles is {n}")
            if "answer" in s or s.get("draw"):
                graded = True
            if "answer" in s and s.get("draw"):
                errs.append(f"{rel}: {s['name']} has both answer and draw")
            if not s.get("clock") and not any(k in s for k in ("given", "answer", "draw")):
                errs.append(f"{rel}: {s['name']} is neither given nor drawn")
        if not graded:
            errs.append(f"{rel}: nothing for the learner to draw")
        if any(s.get("draw") for s in p.get("signals", [])) and not p.get("rules"):
            errs.append(f"{rel}: lanes marked draw need rules to grade them")
        r = p.get("rules")
        if r:
            for key in ("valid", "ready", "data"):
                if r.get(key) not in names:
                    errs.append(f"{rel}: rules.{key} names no signal")
    return errs


# ---------------------------------------------------------------- HDL
def signal(p: dict, name: str) -> dict:
    for s in p["signals"]:
        if s["name"] == name:
            return s
    raise KeyError(name)


def width(s: dict) -> int:
    return int(s.get("width", 1)) if s.get("bus") else 1


def as_int(v, radix: str = "dec") -> int:
    """A lane value as a number. In a `"radix": "hex"` lane, strings are hex, as on the page."""
    if v is None:
        raise ValueError("inputs must have a value in every cycle")
    if isinstance(v, str) and (radix == "hex" or v.lower().startswith("0x")):
        return int(v, 16)
    return int(v)


def vhdl_tb(p: dict, v: dict) -> str:
    n = p["cycles"]
    clk = v["clock"]
    decl, consts, apply, show, ports = [], [], [], [], [f"{clk} => {clk}"]
    for name in v["inputs"]:
        s = signal(p, name)
        w = width(s)
        typ = "std_logic" if w == 1 else f"std_logic_vector({w - 1} downto 0)"
        decl.append(f"  signal {name} : {typ};")
        vals = ", ".join(str(as_int(x, s.get("radix", "dec"))) for x in s["given"])
        consts.append(f"  constant V_{name} : int_array(0 to {n - 1}) := ({vals});")
        if w == 1:
            apply.append(f"      {name} <= '1' when V_{name}(k) /= 0 else '0';")
        else:
            apply.append(f"      {name} <= std_logic_vector(to_unsigned(V_{name}(k), {w}));")
        ports.append(f"{name} => {name}")
    for name in v["outputs"]:
        s = signal(p, name)
        w = width(s)
        typ = "std_logic" if w == 1 else f"std_logic_vector({w - 1} downto 0)"
        decl.append(f"  signal {name} : {typ};")
        ports.append(f"{name} => {name}")
        if w == 1:
            show.append(f'      report "WAVE " & integer\'image(k) & " {name} " & std_logic\'image({name});')
        else:
            show.append(
                f'      if is_x({name}) then report "WAVE " & integer\'image(k) & " {name} X"; '
                f'else report "WAVE " & integer\'image(k) & " {name} " & integer\'image(to_integer(unsigned({name}))); end if;'
            )
    generics = v.get("generics") or {}
    gmap = f" generic map ({', '.join(f'{k} => {val}' for k, val in generics.items())})" if generics else ""
    return f"""library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_wave is
end entity;

architecture sim of tb_wave is
  type int_array is array (natural range <>) of integer;
  signal {clk} : std_logic := '1';  -- no edge at time 0: cycle 0 is the starting state
{chr(10).join(decl)}
{chr(10).join(consts)}
begin
  dut : entity work.{v['top']}{gmap} port map ({', '.join(ports)});
  {clk} <= not {clk} after {PERIOD_NS // 2} ns;

  stim : process
  begin
    for k in 0 to {n - 1} loop
      if k > 0 then
        wait for (k * {PERIOD_NS} + 1) * 1 ns - now;
      end if;
{chr(10).join(apply)}
      wait for (k * {PERIOD_NS} + {PERIOD_NS - 1}) * 1 ns - now;
{chr(10).join(show)}
    end loop;
    std.env.finish;
  end process;
end architecture;
"""


def verilog_tb(p: dict, v: dict) -> str:
    n = p["cycles"]
    clk = v["clock"]
    decl, init, apply, show, ports = [], [], [], [], [f".{clk}({clk})"]
    for name in v["inputs"]:
        s = signal(p, name)
        w = width(s)
        decl.append(f"  reg {'' if w == 1 else f'[{w - 1}:0] '}{name};")
        decl.append(f"  reg [31:0] V_{name} [0:{n - 1}];")
        init += [f"    V_{name}[{k}] = {as_int(x, s.get('radix', 'dec'))};" for k, x in enumerate(s["given"])]
        apply.append(f"      {name} = V_{name}[k];")
        ports.append(f".{name}({name})")
    for name in v["outputs"]:
        s = signal(p, name)
        w = width(s)
        decl.append(f"  wire {'' if w == 1 else f'[{w - 1}:0] '}{name};")
        ports.append(f".{name}({name})")
        show.append(f'      $display("WAVE %0d {name} %0d", k, {name});')
    generics = v.get("generics") or {}
    gmap = f" #({', '.join(f'.{k}({val})' for k, val in generics.items())})" if generics else ""
    return f"""`timescale 1ns / 1ps
module tb_wave;
  reg {clk} = 1'b1;  // no edge at time 0: cycle 0 is the starting state
{chr(10).join(decl)}
  integer k;
  {v['top']}{gmap} dut ({', '.join(ports)});
  initial begin
{chr(10).join(init)}
    for (k = 0; k < {n}; k = k + 1) begin
{chr(10).join(apply)}
      if (k == 0) #{PERIOD_NS - 1}; else #{PERIOD_NS - 2};
{chr(10).join(show)}
      #2;
    end
    $finish;
  end
  always #{PERIOD_NS // 2} {clk} = ~{clk};
endmodule
"""


WAVE_RE = re.compile(r"WAVE (\d+) (\w+) (\S+)")


def parse(out: str) -> dict[tuple[str, int], str]:
    got = {}
    for m in WAVE_RE.finditer(out):
        val = m.group(3).strip("'").upper()
        got[(m.group(2), int(m.group(1)))] = val
    return got


def run(cmd: list[str], cwd: Path) -> str:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:2])} failed:\n{r.stdout}{r.stderr}")
    return r.stdout + r.stderr


def simulate(path: Path, p: dict, lang: str, sources: list[Path]) -> dict[tuple[str, int], str]:
    v = p["verify"]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        if lang == "vhdl":
            (t / "tb_wave.vhd").write_text(vhdl_tb(p, v))
            files = [str(s) for s in sources] + ["tb_wave.vhd"]
            run(["ghdl", "-a", "--std=08", *files], t)
            run(["ghdl", "-e", "--std=08", "tb_wave"], t)
            return parse(run(["ghdl", "-r", "--std=08", "tb_wave"], t))
        (t / "tb_wave.v").write_text(verilog_tb(p, v))
        run(["iverilog", "-g2012", "-o", "sim.vvp", "-s", "tb_wave", *[str(s) for s in sources], "tb_wave.v"], t)
        return parse(run(["vvp", "-n", "sim.vvp"], t))


def expected(p: dict) -> dict[tuple[str, int], str]:
    want = {}
    for name in p["verify"]["outputs"]:
        s = signal(p, name)
        lane = s.get("answer", s.get("given"))
        for k, x in enumerate(lane):
            if x is not None:
                want[(name, k)] = str(as_int(x, s.get("radix", "dec")))
    return want


def check_hdl(paths: list[Path]) -> tuple[list[str], int]:
    errs: list[str] = []
    runs = 0
    for path in paths:
        p = load(path)
        if "verify" not in p:
            continue
        rel = path.relative_to(ROOT)
        srcs = [(path.parent / s).resolve() for s in p["verify"]["sources"]]
        missing = [s for s in srcs if not s.exists()]
        if missing:
            errs.append(f"{rel}: verify source not found: {missing[0]}")
            continue
        groups = {
            "vhdl": [s for s in srcs if s.suffix in (".vhd", ".vhdl")],
            "verilog": [s for s in srcs if s.suffix in (".v", ".sv")],
        }
        want = expected(p)
        for lang, files in groups.items():
            if not files:
                continue
            tool = "ghdl" if lang == "vhdl" else "iverilog"
            if not shutil.which(tool):
                errs.append(f"{rel}: {tool} is not installed")
                continue
            try:
                got = simulate(path, p, lang, files)
            except Exception as exc:  # noqa: BLE001  report and keep going
                errs.append(f"{rel} [{lang}]: {exc}")
                continue
            runs += 1
            bad = [(sig, k, w, got.get((sig, k))) for (sig, k), w in sorted(want.items(), key=lambda i: (i[0][0], i[0][1])) if got.get((sig, k)) != w]
            for sig, k, w, g in bad[:5]:
                errs.append(f"{rel} [{lang}]: {sig} in cycle {k} is {g} in simulation, the puzzle says {w}")
            if not bad:
                print(f"  ok  {rel} [{lang}] {len(want)} graded cells match")
    return errs, runs


# ---------------------------------------------------------------- rules
def check_rules(paths: list[Path]) -> list[str]:
    ruled = [str(p) for p in paths if "rules" in load(p) or any("answer" in s for s in load(p)["signals"])]
    if not ruled:
        return []
    if not shutil.which("node"):
        return ["node is not installed: cannot run the site's grading model"]
    script = ROOT / "site" / "scripts" / "check-waves.ts"
    r = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", str(script), *ruled],
        capture_output=True,
        text=True,
        timeout=120,
    )
    sys.stdout.write(r.stdout)
    return [line for line in r.stderr.splitlines() if line.strip()] if r.returncode else []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-hdl", action="store_true", help="skip the simulator runs")
    ap.add_argument("--no-rules", action="store_true", help="skip grading with the site model (Node)")
    args = ap.parse_args()
    paths = puzzles()
    print(f"{len(paths)} timing puzzles")
    errs = check_structure(paths)
    runs = 0
    if not errs and not args.no_hdl:
        hdl_errs, runs = check_hdl(paths)
        errs += hdl_errs
    if not errs and not args.no_rules:
        errs += check_rules(paths)
    for e in errs:
        print(f"ERROR {e}", file=sys.stderr)
    if errs:
        return 1
    print(f"check_waves: OK ({runs} simulator runs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
