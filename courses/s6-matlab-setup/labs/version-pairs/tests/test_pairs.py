# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The table is well formed and the script reads it the way the vendors' pages do."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pairs  # noqa: E402


def calls(matlab, vivado, **kw):
    return [v.call for v in pairs.judge(matlab, vivado, **kw)]


def test_the_course_pair():
    assert calls("R2025b", "2026.1") == ["yes", "no", "yes", "no"]


def test_hdl_coder_pair_is_not_a_model_composer_pair():
    assert calls("R2026b", "2025.1") == ["yes", "yes", "no", "no"]


def test_casper_pair_is_consistent_with_s5():
    """S5 uses R2022a with Vivado 2023.1: a Model Composer pair, not an HDL Coder one."""
    rows = pairs.judge("R2022a", "2023.1")
    assert rows[2].call == "yes" and "Update 6" in rows[2].why
    assert rows[1].call == "no"


def test_supported_board_follows_the_vivado_verdict():
    assert calls("R2026b", "2025.1", board="ZCU208")[3] == "yes"
    assert calls("R2026b", "2026.1", board="ZCU208")[3] == "no"


def test_no_pair_suits_both():
    """If a release ever does, this fails, and the lesson that says none does needs an edit."""
    assert pairs.both() == []


def test_older_vivado_asks_for_a_check():
    assert calls("R2026b", "2024.1")[1] == "check"


def test_versions_only_go_forward():
    order = [pairs.vivado_key(v) for v in pairs.HDL.values()]
    assert order == sorted(order)


@pytest.mark.parametrize("matlab,vivado", [("2025b", "2026.1"), ("R2025b", "v2026.1"), ("R2025c", "2026.1")])
def test_typos_are_caught(matlab, vivado):
    with pytest.raises(ValueError):
        pairs.judge(matlab, vivado)
