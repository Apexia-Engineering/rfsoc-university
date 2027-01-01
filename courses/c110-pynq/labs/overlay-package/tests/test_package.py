# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The lookup order, the package checker, and the real package from module 9."""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
PACKAGE = LAB.parent / "capture-overlay"
sys.path.insert(0, str(LAB))

import check_package as cp  # noqa: E402
import find_overlay as fo  # noqa: E402


def put(*paths):
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")


def test_lookup_order(tmp_path):
    here, pynq, mine = tmp_path / "nb", tmp_path / "pynq", tmp_path / "mine"
    here.mkdir()
    put(pynq / "base/base.bit", mine / "capture/capture.bit", mine / "capture.bit")
    look = lambda n: fo.matches(n, [pynq, mine], here)          # noqa: E731
    assert look("base.bit") == [pynq / "base/base.bit"]
    assert look("capture.bit") == [mine / "capture/capture.bit", mine / "capture.bit"]
    assert look("other.bit") == []
    # A copy left in the notebook's folder wins over the installed one.
    put(here / "capture.bit")
    assert look("capture.bit")[0] == here / "capture.bit"
    assert look(str(mine / "capture.bit")) == [mine / "capture.bit"], "an absolute path is used as it is"


@pytest.fixture
def tree(tmp_path):
    """The real package, with stand-ins for the bitstream Vivado would make."""
    root = tmp_path / "pkg"
    root.mkdir()
    shutil.copy(PACKAGE / "pyproject.toml", root)
    shutil.copytree(PACKAGE / "rfsocu_capture", root / "rfsocu_capture", ignore=shutil.ignore_patterns("__pycache__", "capture"))
    put(root / "rfsocu_capture/overlays/capture/capture.bit", root / "rfsocu_capture/overlays/capture/capture.hwh")
    return root


def check(root):
    return cp.problems(*cp.from_tree(root))


def test_the_module_9_package_is_complete(tree):
    assert check(tree) == []


def edit(root, old, new):
    p = root / "pyproject.toml"
    text = p.read_text(encoding="utf-8")
    assert old in text
    p.write_text(text.replace(old, new), encoding="utf-8")


@pytest.mark.parametrize(("breakage", "says"), [
    (lambda r: (r / "rfsocu_capture/overlays/capture/capture.hwh").unlink(), "no .hwh of the same name"),
    (lambda r: edit(r, '"*/*.bit", ', ""), "no .bit file is included"),
    (lambda r: edit(r, '"pynq.overlays"]', '"pynq.overlay"]'), "no pynq.overlays entry point"),
    (lambda r: edit(r, '"rfsocu_capture.overlays"\n', '"rfsocu_capture.bitstreams"\n'), "is not in the package"),
    (lambda r: edit(r, '["numpy"]', '["numpy>=2"]'), "can make pip change NumPy"),
])
def test_the_checker_names_each_mistake(tree, breakage, says):
    breakage(tree)
    assert any(says in p for p in check(tree)), check(tree)


@pytest.mark.skipif(importlib.util.find_spec("setuptools") is None, reason="setuptools is not installed here")
def test_the_wheel_holds_the_overlay(tree, tmp_path):
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-q",
                    "-w", str(tmp_path / "dist"), str(tree)], check=True)
    wheel = next((tmp_path / "dist").glob("*.whl"))
    files, entries, needs = cp.from_wheel(wheel)
    assert "rfsocu_capture/overlays/capture/capture.bit" in files
    assert cp.problems(files, entries, needs) == []
