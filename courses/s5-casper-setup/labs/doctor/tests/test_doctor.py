# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A complete pretend setup passes. Then each mistake people make is made once, and must be named."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import casper_doctor as doctor  # noqa: E402


def touch(path: Path, text: str = "", mode: int = 0o755):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)


def clone(path: Path, branch: str):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "symbolic-ref", "HEAD", f"refs/heads/{branch}"], check=True)


@pytest.fixture
def setup(tmp_path):
    """Folders and stub programs laid out like a real m2022a installation."""
    xil, mat = tmp_path / "Xilinx", tmp_path / "MATLAB/R2022a"
    touch(mat / "bin/matlab")
    touch(mat / "VersionInfo.xml", "<MathWorks_version_info><release>R2022a</release><description>Update 6</description></MathWorks_version_info>")
    touch(xil / "Vivado/2023.1/bin/vivado")
    for tool in ("vivado", "xsct", "dtc"):
        touch(xil / f"bin/{tool}")
    touch(xil / "Model_Composer/2023.1/settings64.sh", f'PATH="{xil}/bin:/usr/bin:/bin"\n')
    clone(tmp_path / "mlib_devel", "m2022a")
    (tmp_path / "mlib_devel/casper_library").mkdir()
    touch(tmp_path / "mlib_devel/startsg")
    clone(tmp_path / "device-tree-xlnx", "xlnx_rel_v2023.1")
    touch(tmp_path / "venv/bin/python", "#!/bin/sh\necho 3.8\necho 0.4.4\n")
    touch(tmp_path / "os-release", 'ID=ubuntu\nVERSION_ID="20.04"\n')
    touch(tmp_path / "mlib_devel/startsg.local", f"""\
export XILINX_PATH={xil}/Vivado/2023.1
export COMPOSER_PATH={xil}/Model_Composer/2023.1
export MATLAB_PATH={mat}
export PLATFORM=lin64
export JASPER_BACKEND=vitis
export XLNX_DT_REPO_PATH={tmp_path}/device-tree-xlnx
export CASPER_PYTHON_VENV_ON_START={tmp_path}/venv
""")
    return tmp_path


def run(root):
    found = doctor.examine(root / "mlib_devel/startsg.local", os_release=root / "os-release")
    return {what: (status, when, seen) for status, when, what, seen in found if status != "ok"}


def edit(root, old, new):
    f = root / "mlib_devel/startsg.local"
    assert old in f.read_text()
    f.write_text(f.read_text().replace(old, new))


def test_a_complete_setup_passes(setup):
    assert run(setup) == {}


@pytest.mark.parametrize("old, new, what, when", [
    ("JASPER_BACKEND=vitis", "JASPER_BACKEND=vivado", "JASPER_BACKEND", "the end"),
    ("export XLNX_DT", "XLNX_DT", "device tree", "the end"),
    ("export XLNX_DT", "#export XLNX_DT", "device tree", "the end"),
    ("device-tree-xlnx", "device-tree", "device tree", "the end"),
    ("Model_Composer/2023.1", "Vitis/2023.1", "COMPOSER_PATH", "start"),
    ("Vivado/2023.1", "Vivado", "XILINX_PATH", "start"),
    ("/venv", "/vnev", "Python", "early"),
    ("export PLATFORM", "export XILINXD_LICENCE_FILE=2100@host\nexport PLATFORM", "license", "start"),
])
def test_one_wrong_line(setup, old, new, what, when):
    edit(setup, old, new)
    status, seen_when, _ = run(setup)[what]
    assert (status, seen_when) == ("FAIL", when)


def test_versions_that_do_not_belong_together(setup):
    clone(setup / "mlib_devel", "m2021a")
    bad = run(setup)
    assert bad["MATLAB"][0] == bad["Vivado"][0] == "FAIL" and "R2021a" in bad["MATLAB"][2]


def test_device_tree_on_the_wrong_release(setup):
    clone(setup / "device-tree-xlnx", "master")
    status, when, seen = run(setup)["device tree"]
    assert (status, when) == ("FAIL", "the end") and "xlnx_rel_v2023.1" in seen


def test_a_tool_the_last_step_needs(setup):
    (setup / "Xilinx/bin/xsct").unlink()
    status, when, seen = run(setup)["xsct"]
    assert (status, when) == ("FAIL", "the end") and "Vitis" in seen


def test_python_problems(setup):
    touch(setup / "venv/bin/python", "#!/bin/sh\necho 3.12 odict xml2vhdl\necho 0.1.3\n")
    bad = run(setup)
    assert bad["Python"][0] == bad["packages"][0] == bad["casperfpga"][0] == "FAIL"
    assert "odict" in bad["packages"][2]


def test_warnings_do_not_fail(setup):
    touch(setup / "os-release", 'ID=ubuntu\nVERSION_ID="24.04"\n')
    touch(setup / "MATLAB/R2022a/VersionInfo.xml", "<release>R2022a</release><description>Update 2</description>")
    assert {k: v[0] for k, v in run(setup).items()} == {"system": "warn", "MATLAB": "warn"}


def test_new_folder_layout():
    assert doctor.version_in("/tools/Xilinx/2025.1/Vivado") == "2025.1"
    assert doctor.version_in("/tools/Xilinx/Vivado/2023.1") == "2023.1"
    assert doctor.version_in("/tools/Xilinx/Vivado") == ""
