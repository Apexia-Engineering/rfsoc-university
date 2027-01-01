# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The scripts that need Vitis, Vivado or a board, run against stand-ins that only take notes.

This finds wrong file names, wrong order and typing mistakes. It cannot show that Vitis accepts a call.
"""
import importlib.util
import sys
import types
from pathlib import Path

import pytest

LABS = Path(__file__).resolve().parents[2]
APPS = LABS / "vitis-apps"


def load(name):
    spec = importlib.util.spec_from_file_location(name, APPS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Notes:
    """Any method may be called on it. Each call is written down, and the result is given by `answers`."""

    def __init__(self, log, answers):
        self.log, self.answers = log, answers

    def __getattr__(self, method):
        def call(*args, **kwargs):
            self.log.append((method, args, kwargs))
            answer = self.answers.get(method)
            return answer(*args, **kwargs) if callable(answer) else answer if answer is not None else self
        return call


@pytest.fixture
def vitis(monkeypatch, tmp_path):
    log = []
    stdout = {"value": "psu_uart_0"}
    client = Notes(log, {"get_config": lambda **k: stdout})
    monkeypatch.setitem(sys.modules, "vitis", types.SimpleNamespace(create_client=lambda: client))
    build = load("build")
    monkeypatch.setattr(build, "HERE", tmp_path / "vitis-apps")
    for lab in LABS.iterdir():
        (tmp_path / lab.name).symlink_to(lab) if lab.name != "vitis-apps" else (tmp_path / lab.name).mkdir()

    def imported(from_loc, files, dest_dir_in_cmp):
        for f in files:
            assert (Path(from_loc) / f).is_file(), f"build.py imports {f}, and it is not in {from_loc}"
    client.answers["import_files"] = imported
    return build, log, tmp_path


@pytest.mark.parametrize("program", sorted(load("build").PROGRAMS))
@pytest.mark.parametrize("src", ["solution", "app"])
def test_build_uses_files_that_exist(vitis, program, src):
    build, log, tmp = vitis
    xsa = tmp / "design.xsa"
    xsa.touch()
    with pytest.raises(SystemExit, match="left no"):   # the stand-in builds nothing, and build.py has to notice
        build.build(program, xsa, src=src)
    calls = [name for name, *_ in log]
    assert calls.index("create_platform_component") < calls.index("create_app_component") < calls.index("import_files")
    assert ("set_config", (), {"option": "os", "param": "standalone_stdout", "value": "psu_uart_1"}) in log


def test_build_without_an_xsa_says_what_to_do(vitis):
    build, _, tmp = vitis
    with pytest.raises(SystemExit, match="Export it from Vivado"):
        build.build("hello", tmp / "missing.xsa")


def test_run_loads_in_the_right_order(monkeypatch, tmp_path):
    log = []
    monkeypatch.setitem(sys.modules, "xsdb", types.SimpleNamespace(start_debug_session=lambda: Notes(log, {})))
    run = load("run")
    monkeypatch.setattr(run, "HERE", tmp_path)
    monkeypatch.setattr(run.time, "sleep", lambda s: log.append(("sleep", (), {})))
    work = tmp_path / "build" / "hello"
    for f in ("hello/build/hello.elf", "platform/boot/fsbl.elf"):
        (work / f).parent.mkdir(parents=True, exist_ok=True)
        (work / f).touch()
    bit = tmp_path / "a.bit"
    bit.touch()
    run.run("hello", bit, "localhost:3121")
    loads = [Path(args[0]).name if args else name for name, args, _ in log if name in ("dow", "fpga", "con", "sleep")]
    assert loads == ["fpga", "fsbl.elf", "con", "sleep", "hello.elf", "con"]


def test_the_loopback_design_is_wired_completely(tmp_path):
    tcl = LABS.parent.parent / "c120-vivado-rtl" / "labs" / "tcl"
    sys.path.insert(0, str(tcl))
    import dryrun
    if not dryrun.AVAILABLE:
        pytest.skip("no Tcl on this computer")
    r = dryrun.run(Path(__file__).with_name("mock_dma_loop.tcl"), tmp_path)
    assert r.code == 0, r.out
    assert r.addresses["dma"] == (0xA0040000, 64 * 1024)
