# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count the registers with an open synthesizer, Yosys, and compare with counting by hand.

Yosys is not Vivado. But 26 + 1 + 2 registers is a property of the source code, so every tool should
find them, and a design whose outputs are constants should shrink to nothing in every tool.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("yowasp_yosys", reason="needs yowasp-yosys (requirements.txt)")
RTL = Path(__file__).resolve().parent.parent / "rtl"
TYPO = """
module typo(input wire clk, input wire rst_n, output wire [3:0] led);
  wire [3:0] leds;                                 // one letter too many
  blinky b(.clk(clk), .rst_n(rst_n), .led(leds));
  assign led = 4'b0000;
endmodule
"""


def cells(folder: Path, top: str, extra: str = "") -> dict[str, int]:
    """Synthesize for UltraScale+ and return how many of each cell are left."""
    (folder / "blinky.sv").write_text((RTL / "blinky.sv").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "extra.sv").write_text(extra, encoding="utf-8")
    script = f"read_verilog -sv blinky.sv extra.sv; synth_xilinx -family xcup -top {top}; tee -o stat.json stat -json"
    run = "import sys, yowasp_yosys; sys.exit(yowasp_yosys.run_yosys(sys.argv[1:]))"
    r = subprocess.run([sys.executable, "-c", run, "-q", "-p", script], cwd=folder,
                       capture_output=True, text=True, check=False, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads((folder / "stat.json").read_text(encoding="utf-8"))["design"]["num_cells_by_type"]


def registers(found: dict[str, int]) -> int:
    return sum(n for name, n in found.items() if name.startswith("FD"))


def test_the_count_by_hand_is_right(tmp_path):
    assert registers(cells(tmp_path, "blinky")) == 26 + 1 + 2


def test_a_typing_mistake_leaves_nothing(tmp_path):
    found = cells(tmp_path, "typo", TYPO)
    assert registers(found) == 0
    assert not any(name.startswith(("LUT", "CARRY", "BUFG")) for name in found), found
