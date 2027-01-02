#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the evidence for this course's gut checks: take a finished lab design, make one mistake, run it.

    python3 evidence.py                 run every case and compare with expected/
    python3 evidence.py latch           run one case and print what the tools said
    python3 evidence.py --counts        LUTs and flip-flops of the lab designs, from Yosys
    python3 evidence.py --update        write expected/ again (then read the diff)

The lessons show the files in expected/, so a page can never show output that the tools did not give.
Every mistake is a text replacement on the lab's own reference answer, listed in CASES below.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

LAB = Path(__file__).resolve().parent
LABS = LAB.parent
GHDL = os.environ.get("GHDL", "ghdl")
STD = "--std=08"


@dataclass
class Case:
    """Copy `files` into a clean folder, apply `edits` to the first, then analyze and run `tb`."""

    files: list[str]
    tb: str = ""  # file name in tb/, without .vhd; empty means analyze only
    edits: list[tuple[str, str]] = field(default_factory=list)
    generics: list[list[str]] = field(default_factory=lambda: [[]])  # one run for each list
    synth: str = ""  # also synthesize this entity, and show the command
    status: bool = False  # also show the run command and its exit status
    same_netlist: str = ""  # the lab design that must give the same netlist as the edited one


PROBE = """
  -- A probe for the simulator: how many cycles did each state last?
  probe : process (clk)
    type visits_t is array (state_t) of natural;
    variable visits : visits_t := (others => 0);
    variable total  : natural  := 0;
  begin
    if rising_edge(clk) and rst = '0' then
      visits(state) := visits(state) + 1;
      total := total + 1;
      if total = 2000 then
        for s in state_t loop
          std.textio.write(std.textio.output, std.textio.justify(to_string(s), std.textio.left, 10)
            & std.textio.justify(to_string(visits(s)), std.textio.right, 5) & " cycles" & LF);
        end loop;
      end if;
    end if;
  end process probe;

end architecture rtl;"""

CASES: dict[str, Case] = {
    # Module 2: one letter missing from a name in a declaration.
    "one-letter": Case(
        ["fsm/solution/seq_detect.vhd"], edits=[("signal next_state : state_t;", "signal next_stat : state_t;")]
    ),
    # Module 3: a majority voter that forgot one pair.
    "voter": Case(
        ["design-units/solution/majority3.vhd"], "tb_truth",
        [("(a and b) or (a and c) or (b and c)", "(a and b) or (a and c)")],
    ),
    # Module 4: four drivers on one wire, and a multiplexer that is fine.
    "four-drivers": Case(
        ["mux4/solution/mux4_when.vhd"], "tb_mux4",
        [("""  y <= d(0) when sel = "00" else
       d(1) when sel = "01" else
       d(2) when sel = "10" else
       d(3);""",
          """  y <= d(0) when sel = "00" else '0';
  y <= d(1) when sel = "01" else '0';
  y <= d(2) when sel = "10" else '0';
  y <= d(3) when sel = "11" else '0';""")],
    ),
    "same-time": Case(["gut-checks/rtl/mux2_gates.vhd"], "tb_mux2"),
    # Module 5: op is missing from the sensitivity list.
    "stale": Case(["operators/solution/alu8.vhd"], "tb_alu_op", [("process (all)", "process (a, b)")],
                  same_netlist="operators/solution/alu8.vhd"),
    # Module 6: comparing raw vectors, and an adder that wraps as specified.
    "raw-compare": Case(
        ["operators/solution/alu8.vhd"], "tb_alu_lt", [("if signed(a) < signed(b) then", "if a < b then")]
    ),
    "wrap": Case(["operators/solution/alu8.vhd"], "tb_alu_wrap"),
    # Module 7: no default for idx, so nothing assigns it when req is zero.
    "latch": Case(
        ["processes/solution/prio_enc8.vhd"], "tb_prio", [('    idx   <= "000";\n', "")], synth="prio_enc8"
    ),
    # Module 8: an integer that runs out of room.
    "overflow": Case(["gut-checks/rtl/energy.vhd"], "tb_energy"),
    # Module 9: one arrow of the state diagram points to the wrong state; then a lost fallback.
    "visits": Case(
        ["fsm/solution/seq_detect.vhd"], "tb_seq",
        [("next_state <= got_1011 when din", "next_state <= got_1 when din"), ("\nend architecture rtl;", PROBE)],
    ),
    "matches-good": Case(["fsm/solution/seq_detect.vhd"], "tb_seq"),
    "matches-lost": Case(
        ["fsm/solution/seq_detect.vhd"], "tb_seq",
        [("got_1011 when din = '1' else got_10;", "got_1011 when din = '1' else got_none;")],
    ),
    # Module 10: one carry left unconnected, tied to '0'.
    "carry": Case(
        ["structural/solution/adder4.vhd", "structural/rtl/full_adder.vhd"], "tb_adder4",
        [("cin  => carry(2),", "cin  => '0',")],
    ),
    # Module 11: full duty, and a PWM without its shadow register.
    "duty-255": Case(["pwm/solution/pwm8.vhd"], "tb_pwm"),
    "no-shadow": Case(
        ["pwm/solution/pwm8.vhd"], "tb_pwm", [("if count < duty_q then", "if count < unsigned(duty) then")],
        [["-gDUTY_A=200", "-gDUTY_B=50"]],
    ),
    # Module 12: a delay line in a variable, looping the wrong way.
    "var-delay": Case(["gut-checks/rtl/var_delay.vhd"], "tb_delay"),
    # Module 13: the clock has no initial value.
    "silent": Case(
        ["testbench/solution/tb_updown.vhd", "testbench/dut/updown.vhd"], "tb_updown",
        [("signal clk   : std_logic := '0';", "signal clk   : std_logic;")], status=True,
    ),
    # Module 14: a warning at time zero, and a tick that is one clock late.
    "time-zero": Case(["circuits/rtl/comparator.vhd"], "tb_compare"),
    "late-tick": Case(
        ["circuits/rtl/tick_gen.vhd"], "tb_tick",
        [("range 0 to DIVIDE - 1", "range 0 to DIVIDE"), ("count = DIVIDE - 1", "count = DIVIDE")],
    ),
    # Module 15: ties, and truncation instead of rounding.
    "ties": Case(["modern-vhdl/solution/fx_mul.vhd"], "tb_ties"),
    "rounded": Case(["modern-vhdl/solution/fx_mul.vhd"], "tb_mulerr"),
    "truncated": Case(["modern-vhdl/solution/fx_mul.vhd"], "tb_mulerr", [("fixed_round", "fixed_truncate")]),
    # Module 17: bits shifted in from the wrong end, and the baud error budget.
    "palindromes": Case(
        ["uart/solution/uart_rx.vhd"], "tb_rx_bytes",
        [("rx_sync & shreg(7 downto 1)", "shreg(6 downto 0) & rx_sync")],
    ),
    "baud-budget": Case(
        ["uart/solution/uart_rx.vhd"], "tb_rx_baud", generics=[["-gCPB=16"], ["-gCPB=868", "-gBYTES=20"]]
    ),
}

UART = ["uart/solution/uart_rx.vhd", "uart/rtl/uart_tx.vhd", "uart/rtl/uart_echo.vhd", "vunit/rtl/fifo_sync.vhd"]
FIFO_FIRST = ["vunit/rtl/fifo_sync.vhd", *UART[:3]]

# What each design becomes on UltraScale+. Label: files, entity, edits to the first file.
COUNTS: dict[str, tuple[list[str], str, list[tuple[str, str]]]] = {
    "mux4_select": (["mux4/rtl/mux4_select.vhd"], "mux4_select", []),
    "mux4_when": (["mux4/solution/mux4_when.vhd"], "mux4_when", []),
    "mux4_gates": (["mux4/solution/mux4_gates.vhd"], "mux4_gates", []),
    "seg7": (["processes/rtl/seg7.vhd"], "seg7", []),
    "blinker": (["ghdl-flow/rtl/blinker.vhd"], "blinker", []),
    "blinker, no range on count": (
        ["ghdl-flow/rtl/blinker.vhd"], "blinker", [("natural range 0 to HALF_PERIOD - 1", "natural")]),
    "pwm8": (["pwm/solution/pwm8.vhd"], "pwm8", []),
    "pwm8, no shadow register": (
        ["pwm/solution/pwm8.vhd"], "pwm8", [("if count < duty_q then", "if count < unsigned(duty) then")]),
    "popcount16, the loop": (["loops/solution/popcount16.vhd"], "popcount16", []),
    "popcount16, a tree": (["gut-checks/rtl/popcount_tree.vhd"], "popcount_tree", []),
    "delay_line, 8 stages": (["loops/rtl/delay_line.vhd"], "delay_line", [("positive := 4", "positive := 8")]),
    "uart_echo": (UART, "uart_echo", []),
    "uart_echo, FIFO memory reset": (
        FIFO_FIRST, "uart_echo", [("        head  <= 0;", "        mem   <= (others => (others => '0'));\n        head  <= 0;")]),
    "uart_echo, unfinished receiver": (["uart/rtl/uart_rx.vhd", *UART[1:]], "uart_echo", []),
}


def counts() -> str | None:
    """A table of primitives for COUNTS. None when Yosys is not installed."""
    beside = Path(sys.executable).with_name("yowasp-yosys")
    yosys = shutil.which("yowasp-yosys") or shutil.which("yosys") or (str(beside) if beside.exists() else None)
    if yosys is None:
        return None
    lines = [f"{'design':<32}{'LUTs':>5}{'flip-flops':>12}{'latches':>9}{'LUT RAM':>9}{'SRL':>5}"]
    for label, (files, top, edits) in COUNTS.items():
        work = LAB / "build" / re.sub(r"\W+", "-", label)
        copy(work, files, edits, label)
        r = subprocess.run([GHDL, "synth", STD, "--out=verilog", *sorted_for_analysis(files), "-e", top],
                           cwd=work, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"{label}: GHDL could not synthesize it\n{r.stderr}")
        (work / "net.v").write_text(r.stdout, encoding="utf-8")
        script = (f"read_verilog net.v; synth_xilinx -family xcup -flatten -noiopad -top {top}; "
                  "tee -q -o stat.json stat -json")
        subprocess.run([yosys, "-q", "-p", script], cwd=work, check=True, capture_output=True)
        cells = json.loads((work / "stat.json").read_text())["design"]["num_cells_by_type"]

        def total(pattern: str, found: dict = cells) -> int:
            return sum(n for name, n in found.items() if re.match(pattern, name))

        lines.append(f"{label:<32}{total(r'LUT|INV'):>5}{total(r'FD[RSCP]E'):>12}{total(r'LD[CP]E'):>9}"
                     f"{total(r'RAM(?!B)'):>9}{total(r'SRL'):>5}")
    return "\n".join(lines) + "\n"


def sorted_for_analysis(files: list[str]) -> list[str]:
    """File names with the top level last, so every entity is analyzed before it is used."""
    return sorted((Path(f).name for f in files), key=lambda f: f == "uart_echo.vhd")


def copy(work: Path, files: list[str], edits: list[tuple[str, str]], what: str) -> None:
    """Copy lab files into `work`, making the edits in the first one. Each edit must match once."""
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for i, rel in enumerate(files):
        text = (LABS / rel).read_text(encoding="utf-8")
        for old, new in edits if i == 0 else []:
            if text.count(old) != 1:
                raise SystemExit(f"{what}: {rel} no longer holds exactly one {old!r}")
            text = text.replace(old, new)
        (work / Path(rel).name).write_text(text, encoding="utf-8")


def run(name: str) -> str:
    """Everything the tools printed for one case, with the commands a learner would not expect."""
    case = CASES[name]
    work = LAB / "build" / name
    copy(work, case.files, case.edits, name)
    names = [Path(f).name for f in case.files]
    if case.tb and (LAB / "tb" / f"{case.tb}.vhd").exists():
        shutil.copy(LAB / "tb" / f"{case.tb}.vhd", work)
        names.append(f"{case.tb}.vhd")

    def call(*args: str) -> tuple[int, str]:
        r = subprocess.run([GHDL, *args], cwd=work, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    code, said = call("-i", STD, *names) if case.tb else call("-a", STD, *names)
    if not case.tb:
        return said
    code, said = call("-m", STD, case.tb)
    if code:
        raise SystemExit(f"{name}: does not compile\n{said}")
    out = ""
    for g in case.generics:
        code, said = call("-r", STD, case.tb, "--assert-level=error", *g)
        out += said
    if case.status:
        out = f"$ ghdl -r {STD} {case.tb} --assert-level=error\n{out}$ echo $?\n{code}\n"
    if case.same_netlist:
        good = LABS / case.same_netlist
        netlists = [re.sub(r"/\*.*?\*/", "", call("synth", STD, "--out=verilog", str(f), "-e", good.stem)[1])
                    for f in (names[0], good)]  # the comments hold file names, so leave them out
        if "endmodule" not in netlists[0] or netlists[0] != netlists[1]:
            raise SystemExit(f"{name}: synthesis no longer gives the same netlist as {case.same_netlist}")
    if case.synth:
        args = ["synth", STD, names[0], "-e", case.synth]
        out += f"\n$ ghdl {' '.join(args)}\n" + call(*args)[1]
    return out


def main() -> int:
    args = sys.argv[1:]
    update = "--update" in args
    wanted = [a for a in args if not a.startswith("-")]
    if "--counts" in args:
        table = counts()
        if table is None:
            print("Yosys is not installed, so there is nothing to count (pip install yowasp-yosys)")
            return 0
        if update:
            (LAB / "expected" / "counts.txt").write_text(table, encoding="utf-8")
        print(table, end="")
        return 0
    bad = 0
    for name in wanted or CASES:
        if name not in CASES:
            raise SystemExit(f"no case {name}; choose from {', '.join(CASES)}")
        got = run(name)
        expected = LAB / "expected" / f"{name}.txt"
        if update:
            expected.parent.mkdir(exist_ok=True)
            expected.write_text(got, encoding="utf-8")
        if wanted:
            print(got, end="")
        elif not expected.exists() or expected.read_text(encoding="utf-8") != got:
            bad += 1
            print(f"{name}: not what the lesson shows. The tools now say:\n{got}")
        else:
            print(f"{name}: as shown in the lesson")
    if not wanted:
        print(f"gut-checks: {'PASS' if not bad else 'FAIL'}, {len(CASES) - bad} of {len(CASES)} as shown")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
