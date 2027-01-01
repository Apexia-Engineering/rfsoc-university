# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Tests for amdtools.sh against a pretend install with both folder layouts."""
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "amdtools.sh"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for folder in ("2026.1/Vivado", "2026.1/Vitis", "2025.2/Vivado", "Vivado/2023.1"):
        d = tmp_path / folder
        (d / "bin").mkdir(parents=True)
        (d / "settings64.sh").write_text(f'export PATH="{d}/bin:$PATH"\n', encoding="utf-8")
        tool = d / "bin" / "vivado"
        tool.write_text(f"#!/bin/sh\necho {folder}\n", encoding="utf-8")
        tool.chmod(0o755)
    return tmp_path


def bash(root: Path, commands: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", "-c", f'AMD_ROOTS="{root}"; source "{SCRIPT}"; {commands}'],
        capture_output=True, text=True, check=False, env={"PATH": "/usr/bin:/bin", "HOME": str(root)},
    )


def test_lists_both_layouts(root):
    out = bash(root, "amdtools").stdout.splitlines()
    assert len(out) == 4 and any("Vivado/2023.1" in x for x in out) and any("2026.1/Vivado" in x for x in out)


@pytest.mark.parametrize(("version", "folder"), [("2026.1", "2026.1/Vivado"), ("2023.1", "Vivado/2023.1")])
def test_sets_up_the_right_one(root, version, folder):
    r = bash(root, f"amdtools vivado {version} && vivado")
    assert r.returncode == 0 and r.stdout.splitlines()[-1] == folder


def test_refuses_to_stack_two_versions(root):
    r = bash(root, "amdtools vivado 2026.1 && amdtools vivado 2023.1; vivado")
    assert "already set up for Vivado 2026.1" in r.stderr
    assert r.stdout.splitlines()[-1] == "2026.1/Vivado"


def test_missing_version_says_so(root):
    r = bash(root, "amdtools vivado 2021.1")
    assert r.returncode == 1 and "no Vivado 2021.1" in r.stderr


def test_what_goes_wrong_without_it(root):
    """Source two releases by hand and the shell has half of each. Module 9 shows this output."""
    vitis = root / "2026.1" / "Vitis" / "bin"
    (vitis / "v++").write_text("#!/bin/sh\n", encoding="utf-8")
    (vitis / "v++").chmod(0o755)
    with (root / "2026.1" / "Vivado" / "settings64.sh").open("a", encoding="utf-8") as f:
        f.write(f'export PATH="$PATH:{vitis}"\n')  # one settings file that brings in both products
    r = bash(root, 'source "$AMD_ROOTS/2026.1/Vivado/settings64.sh"; source "$AMD_ROOTS/Vivado/2023.1/settings64.sh"; '
                   "command -v vivado; command -v v++")
    assert r.stdout.splitlines() == [f"{root}/Vivado/2023.1/bin/vivado", f"{root}/2026.1/Vitis/bin/v++"]
