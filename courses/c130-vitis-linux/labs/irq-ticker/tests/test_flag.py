# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""flag.c has to end when it is right. What the version without volatile does is up to the compiler."""
import os
import subprocess
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("flags", [["-O0", "-DWITH_VOLATILE"], ["-O2", "-DWITH_VOLATILE"]])
def test_with_volatile_it_ends(tmp_path, flags):
    exe = tmp_path / "flag"
    subprocess.run([os.environ.get("CC", "gcc"), *flags, str(LAB / "flag.c"), "-o", str(exe)], check=True)
    assert subprocess.run([str(exe)], capture_output=True, text=True, timeout=10).stdout == "it came\n"
