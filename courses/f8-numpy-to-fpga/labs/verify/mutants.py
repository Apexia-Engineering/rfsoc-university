# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One-line bugs to plant in fir_pipe, so you can test the test.

Each entry replaces one piece of text in the source. A testbench is as good as
the number of these it notices.
"""
from __future__ import annotations

from pathlib import Path

LAB = Path(__file__).resolve().parent

# name: (what it does, SystemVerilog old and new text, VHDL old and new text)
MUTANTS: dict[str, tuple[str, tuple[str, str], tuple[str, str]]] = {
    "no-rounding": (
        "drops the low bits instead of rounding",
        ("(sum[LEVELS][0] + HALF) >>> SHIFT", "sum[LEVELS][0] >>> SHIFT"),
        ("shift_right(sum(LEVELS)(0) + HALF, SHIFT)", "shift_right(sum(LEVELS)(0), SHIFT)"),
    ),
    "gap-shifts": (
        "the delay line moves on every clock, valid or not",
        ("end else if (s_valid) begin\n      tap[0]", "end else begin\n      tap[0]"),
        ("elsif s_valid = '1' then\n        tap <=", "else\n        tap <="),
    ),
    "sum-32-bits": (
        "the sum is kept in 32 bits, as an int32_t would",
        ("localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;", "localparam int ACC_BITS = 32;"),
        ("sum(LEVELS)(0) + HALF", "resize(sum(LEVELS)(0)(31 downto 0), ACC_BITS) + HALF"),
    ),
    "no-low-clamp": (
        "clamps at the top of the range but not at the bottom",
        ("else if (rounded < BOT)", "else if (1'b0)"),
        ("elsif rounded < BOT then", "elsif false then"),
    ),
    "tap-30-missing": (
        "the last tap never gets its multiplier",
        ("if (k < N) begin : g_tap", "if (k < N - 1) begin : g_tap"),
        ("if k < N_TAPS generate", "if k < N_TAPS - 1 generate"),
    ),
    "valid-early": (
        "valid comes out one clock before its data",
        ("m_valid = valid[LATENCY-1]", "m_valid = valid[LATENCY-2]"),
        ("m_valid <= valid(LATENCY - 1)", "m_valid <= valid(LATENCY - 2)"),
    ),
    "never-valid": (
        "valid never comes out at all",
        ("m_valid = valid[LATENCY-1]", "m_valid = 1'b0"),
        ("m_valid <= valid(LATENCY - 1)", "m_valid <= '0'"),
    ),
}

# This one changes the source and not the behavior. No test can catch it, and
# none should. Module 5 asks why.
EQUIVALENT: dict[str, tuple[str, tuple[str, str], tuple[str, str]]] = {
    "taps-reversed": (
        "the taps are used in the opposite order",
        ("fir_coefs_pkg::coef(k)", "fir_coefs_pkg::coef(N - 1 - k)"),
        ("to_signed(COEF(k), H_BITS)", "to_signed(COEF(N_TAPS - 1 - k), H_BITS)"),
    ),
}


def write(name: str, hdl: str) -> Path:
    """Write the mutated source under build/ and return its path."""
    _, sv, vhdl = (MUTANTS | EQUIVALENT)[name]
    old, new = sv if hdl == "sv" else vhdl
    ext = "sv" if hdl == "sv" else "vhd"
    text = (LAB / "rtl" / f"fir_pipe.{ext}").read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{name}: expected to find {old!r} once in fir_pipe.{ext}, found {text.count(old)}"
    path = LAB / "build" / "mutants" / name / f"fir_pipe.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace(old, new), encoding="utf-8")
    return path
