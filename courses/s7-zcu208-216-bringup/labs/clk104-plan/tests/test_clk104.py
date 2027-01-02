# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The register decoder against the frequencies AMD publishes for this card, and broken plans."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import clk104_plan as cp  # noqa: E402


def lmk(**change):
    r = dict(cp.PYNQ_LMK)
    r.update({int(k[1:], 16): v for k, v in change.items()})
    return cp.decode_lmk(r)


def lmx(**change):
    r = dict(cp.PYNQ_LMX)
    r.update({int(k[1:]): v for k, v in change.items()})
    return cp.decode_lmx(r, 245.76)


def test_outputs_match_the_evaluation_tools_clock_page():
    # AMD's quick start shows these numbers for the same card: 245.76 on outputs 0, 4, 6 and 12,
    # 122.88 on output 8, SYSREF 7.68.
    d = lmk()
    assert d["vco_mhz"] == pytest.approx(2457.6)
    assert {k: round(v, 3) for k, v in d["outputs"].items()} == {0: 245.76, 4: 245.76, 6: 245.76, 8: 122.88, 12: 245.76}
    assert d["sysref_mhz"] == pytest.approx(7.68)


def test_pll_phase_detectors_match_ug1437():
    d = lmk()
    assert d["pll1_pd_mhz"][1] == pytest.approx(0.08)
    assert d["pll1_feedback_mhz"] == pytest.approx(0.08)
    assert d["pll2_pd_mhz"] == pytest.approx(6.4)
    assert lmx()["pd_mhz"] == pytest.approx(24.576)


def test_wide_register_fields_use_all_their_bits():
    # PLL2_P is 3 bits and 0 means 8; the reference divider spans two registers.
    assert lmk(x162=0xA4)["vco_mhz"] == pytest.approx(6.4 * 5 * 192)
    assert lmk(x162=0x04)["vco_mhz"] == pytest.approx(6.4 * 8 * 192)
    assert lmk(x155=0x01)["pll1_pd_mhz"][1] == pytest.approx(10 / (256 + 125))
    assert lmk(x155=0x01)["pll1_pd_mhz"][0] == pytest.approx(10 / 125)        # the other input has its own divider


def test_holdover_is_allowed_in_the_stock_file():
    assert lmk()["holdover"] and not lmk(x150=0x12)["holdover"]


def test_lmx_makes_the_tile_reference_on_port_a_only():
    d = lmx()
    assert d["vco_mhz"] == pytest.approx(7864.32)
    assert d["A_mhz"] == pytest.approx(491.52)
    assert d["B_mhz"] is None
    assert d["integer"]


def test_stock_file_ignores_the_sma():
    assert lmk()["input"] == 1                            # CLKin1, the TCXO, selected by hand


def test_external_changes_one_field_and_nothing_else():
    words = [(a << 8) | v for a, v in cp.PYNQ_LMK.items()]
    new = cp.use_external(words)
    assert [hex(a) for a, b in zip(words, new) if a != b] == ["0x1471a"]
    assert [hex(b) for a, b in zip(words, new) if a != b] == ["0x1470a"]
    a, b = cp.decode_lmk(cp.lmk_registers(words)), cp.decode_lmk(cp.lmk_registers(new))
    assert b["input"] == 0
    assert {k: v for k, v in a.items() if k != "input"} == {k: v for k, v in b.items() if k != "input"}


def test_external_refuses_a_file_for_another_chip():
    with pytest.raises(ValueError, match="0x147"):
        cp.use_external([0x002418, 0x010808])


def test_output_ref_is_sysref_not_ten_megahertz():
    assert lmk()["output_ref_mhz"] == pytest.approx(7.68)
    assert lmk(x12F=0x00)["output_ref_mhz"] is None
    assert lmk(x12C=0x02, x12F=0x33)["output_ref_mhz"] == pytest.approx(245.76)


def test_stock_plan_is_sound():
    assert cp.check(lmk(), lmx()) == []


@pytest.mark.parametrize("change,message", [
    ({"x168": 0xC8}, "does not divide"),                  # VCO still in range, but SYSREF moved
    ({"x168": 0xD8}, "outside 2370 to 2630"),
    ({"x13B": 0x41}, "does not divide"),
    ({"x13A": 0x00, "x13B": 0xA0}, "not below 10 MHz"),
    ({"x156": 0x64}, "PLL1 cannot lock to CLKin1: 100 kHz against 80 kHz"),
])
def test_broken_plans_are_caught(change, message):
    import re
    bad = cp.check(lmk(**change), lmx())
    assert bad and any(re.search(message, b) for b in bad), bad


def test_lmx_out_of_range():
    assert any("LMX VCO" in b for b in cp.check(lmk(), lmx(r36=250)))


def test_zero_delay_uses_the_feedback_path():
    # 160/32 x 2 x 300 = 3000 MHz, SYSREF 3000/600 = 5 MHz fed back, N = 1, R = 2 from 10 MHz.
    d = lmk(x138=0x20, x13A=0x02, x13B=0x58, x13F=0x0D, x147=0x4A, x154=2, x156=2, x159=0, x15A=1,
            x161=0x20, x167=0x01, x168=0x2C)
    assert d["zero_delay"] and d["input"] is None and d["auto_inputs"] == [0, 1]
    assert d["vco_mhz"] == pytest.approx(3000) and d["pll1_feedback_mhz"] == pytest.approx(5)
    assert cp.check(d, {"vco_mhz": 8000, "A_mhz": 4000, "B_mhz": None}, 4000, 500) == []


def test_offset():
    assert cp.offset_hz(1000, 1) == pytest.approx(1000)
    assert cp.offset_hz(2400, -0.5) == pytest.approx(-1200)


def test_reads_a_tics_export(tmp_path):
    f = tmp_path / "LMK04828_1.0.txt"
    f.write_text("R0 (INIT)\t0x000090\nR327\t0x01471A\nR327\t0x01470A\n")
    assert cp.lmk_registers(cp.read_tics(str(f)))[0x147] == 0x0A      # the last write wins
    f.write_text("nothing here\n")
    with pytest.raises(ValueError):
        cp.read_tics(str(f))


def test_command_line(capsys):
    assert cp.main([]) == 0
    out = capsys.readouterr().out
    assert "on-board 10 MHz TCXO (manual)" in out and "plan OK" in out
    assert cp.main(["--external"]) == 0
    assert "SMA J11 (manual)" in capsys.readouterr().out
    assert cp.main(["--tile", "4000", "--fabric", "500"]) == 1        # 7.68 MHz does not fit 4000 MSPS
    assert cp.main(["--ppm", "1"]) == 0
