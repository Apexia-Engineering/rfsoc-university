# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check the constraint file against the HDL and against the board manual, with no Vivado.

Vivado drops a constraint that names a port it cannot find. It prints a critical warning and
carries on, so a typing mistake costs you a build. These checks take a second.
"""
from __future__ import annotations

import re
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
XDC = (LAB.parent / "blinky-vivado" / "blinky_4x2.xdc").read_text(encoding="utf-8")
LINES = [ln for ln in XDC.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]

# From Real Digital's RFSoC 4x2 Reference Manual, Rev A6, Appendix A.
MANUAL = {
    "sys_clk_p": "AM15", "sys_clk_n": "AN15",  # SYS_CLK_100M_P and _N
    "urst_n": "AN12",  # URST_B
    "led[0]": "AR11", "led[1]": "AW10", "led[2]": "AT11", "led[3]": "AU10",  # PL_USER_LED0 to 3
}


def ports_in(text: str) -> list[str]:
    """The names inside [get_ports ...]: one name, or a {list of names}."""
    m = re.search(r"\[get_ports\s+(\{[^}]*\}|[^\]\s]+)\s*\]", text)
    return m[1].strip("{}").split() if m else []


def matches(pattern: str) -> list[str]:
    rx = re.escape(pattern).replace(r"\*", r"\d+")
    return [p for p in MANUAL if re.fullmatch(rx, p)]


def with_property(name: str) -> dict[str, str]:
    out = {}
    for ln in LINES:
        if m := re.match(rf"set_property\s+{name}\s+(\S+)\s", ln):
            out.update({p: m[1] for pattern in ports_in(ln) for p in matches(pattern)})
    return out


def hdl_ports() -> set[str]:
    """Expand led(3 downto 0) from the VHDL entity into led[0] to led[3]."""
    vhdl = (LAB / "rtl" / "blinky_4x2.vhd").read_text(encoding="utf-8")
    entity = vhdl[vhdl.index("entity blinky_4x2"):vhdl.index("end entity")]
    out = set()
    for name, kind in re.findall(r"^\s+(\w+)\s*:\s*(?:in|out)\s+(.*)$", entity, re.M):
        m = re.search(r"\((\d+) downto (\d+)\)", kind)
        out |= {f"{name}[{i}]" for i in range(int(m[2]), int(m[1]) + 1)} if m else {name}
    return out


def test_every_constraint_names_a_real_port():
    for ln in LINES:
        for pattern in ports_in(ln):
            assert matches(pattern), f"no such port: {pattern}\n  {ln}"


def test_hdl_and_manual_name_the_same_ports():
    assert hdl_ports() == set(MANUAL)


def test_the_verilog_top_has_the_same_ports():
    sv = (LAB / "rtl" / "blinky_4x2.sv").read_text(encoding="utf-8")
    header = sv[sv.index("module blinky_4x2"):sv.index(");")]
    names = set(re.findall(r"logic\s+(?:\[\d+:\d+\]\s+)?(\w+)", header))
    assert names == {p.split("[")[0] for p in MANUAL}


def test_pins_match_the_manual():
    assert with_property("PACKAGE_PIN") == MANUAL


def test_every_port_has_an_io_standard():
    std = with_property("IOSTANDARD")
    assert set(std) == set(MANUAL)
    assert std["sys_clk_p"] == std["sys_clk_n"] == "LVDS"
    assert {v for p, v in std.items() if not p.startswith("sys_clk")} == {"LVCMOS18"}


def test_the_ac_coupled_clock_gets_its_bias():
    assert with_property("DQS_BIAS")["sys_clk_p"] == "TRUE"
    assert with_property("EQUALIZATION")["sys_clk_p"] == "EQ_LEVEL0"


def test_clock_period_agrees_with_the_counter():
    """If these two ever disagree, timing is checked for one clock and the LED counts another."""
    period = float(re.search(r"create_clock .*-period\s+([\d.]+)", XDC)[1])
    hz = int(re.search(r"CLK_HZ\s*=>\s*([\d_]+)", (LAB / "rtl" / "blinky_4x2.vhd").read_text(encoding="utf-8"))[1].replace("_", ""))
    assert period == 1e9 / hz == 10.0
