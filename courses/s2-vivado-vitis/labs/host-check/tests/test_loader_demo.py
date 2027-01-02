# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The loader demo prints what module 2 says it prints."""
import platform
import shutil
import subprocess
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parent.parent / "loader-demo" / "demo.sh"


@pytest.mark.skipif(
    shutil.which("gcc") is None or platform.machine() != "x86_64" or platform.system() != "Linux",
    reason="needs gcc on x86-64 Linux",
)
def test_a_link_helps_only_when_no_version_is_asked_for():
    r = subprocess.run(["bash", str(DEMO)], capture_output=True, text=True, check=False)
    if "no libtinfo.so.6" in r.stdout:
        pytest.skip("this system has no libtinfo.so.6")
    lines = r.stdout.splitlines()
    assert len(lines) == 4, r.stdout + r.stderr
    assert "cannot open shared object file" in lines[0]
    assert lines[1] == "a link to version 6, plain program: runs"
    assert "version `NCURSES_TINFO_5.0.19991023' not found" in lines[3]
