# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import matrix as m  # noqa: E402


def test_points():
    assert m.points("20.04", 0, 2) == ["20.04", "20.04.1", "20.04.2"]


def test_m2022a_is_the_row_everyone_agrees_on():
    assert m.problems("2023.1", "R2022a", "20.04", "3.8") == []
    assert m.overlap("2023.1", "R2022a") == ["18.04.4", "18.04.5", "18.04.6", "20.04", "20.04.1", "20.04.2", "20.04.3", "20.04.4", "20.04.5"]


def test_last_point_release_is_past_the_lists():
    assert len(m.problems("2023.1", "R2022a", "20.04.6")) == 2


def test_vivado_alone_would_accept_22_04():
    """Vivado 2023.1 lists 22.04. Model Composer and MATLAB do not: the overlap is what counts."""
    bad = m.problems("2023.1", "R2022a", "22.04.1")
    assert len(bad) == 2 and not any("for Vivado" in b for b in bad)


def test_m2021a_was_tested_outside_amds_list():
    assert m.problems("2021.1", "R2021a", "20.04", "3.8") == ["AMD does not list Ubuntu 20.04 for Model Composer 2021.1"]
    assert all(u.startswith("18.04") or u.startswith("16.04") for u in m.overlap("2021.1", "R2021a"))


def test_m2025a_example_pairs_a_matlab_amd_does_not_list():
    assert "not R2025a" in m.problems("2025.1", "R2025a")[0]
    assert m.problems("2025.1", "R2025a", python="3.8")[1] == "MathWorks does not list Python 3.8 for R2025a"


def test_casper_rows_use_known_releases():
    for _, vivado, matlab, *_ in m.CASPER:
        assert vivado in m.VIVADO and vivado in m.COMPOSER and matlab in m.MATLAB
