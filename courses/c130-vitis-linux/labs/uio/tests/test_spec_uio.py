# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The user-space driver against a core made of a file and a socket. SRC=app tests your file."""
from __future__ import annotations

import ctypes as C
import errno
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "fake"))
from core import WINDOW, FakeCore, regs  # noqa: E402

SRC = os.environ.get("SRC", "solution")
CAPSTONE_SW = LAB.parents[3] / "capstone" / "sw"
RNG = np.random.default_rng(7)
SPECTRA = [RNG.integers(1 << 40, 1 << 58, 4096, dtype=np.uint64) for _ in range(3)]


class Spec(C.Structure):
    _fields_ = [("reg", C.c_void_p), ("size", C.c_size_t), ("reg_fd", C.c_int), ("irq_fd", C.c_int), ("count", C.c_uint32)]


@pytest.fixture(scope="module")
def lib():
    out = LAB / "build" / f"spec-{SRC}.so"
    out.parent.mkdir(exist_ok=True)
    run = subprocess.run([os.environ.get("CC", "cc"), "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-std=gnu11",
                          "-Iapp", f"-I{CAPSTONE_SW}", f"{SRC}/spec_uio.c", "tests/door.c", "-Wl,--wrap=write",
                          "-o", str(out)], cwd=LAB, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    return C.CDLL(str(out), use_errno=True)


@pytest.fixture
def core(tmp_path):
    made = []

    def make(**k):
        made.append(FakeCore(tmp_path, k.pop("results", SPECTRA), **k))
        return made[-1]
    yield make
    for c in made:
        c.close()


def attach(lib, core, size=WINDOW):
    s = Spec()
    return lib.spec_attach(C.byref(s), core.reg_fd, core.irq_fd.fileno(), C.c_size_t(size)), s


def run(lib, s, k=4, timeout=2000):
    power = np.zeros(4096, dtype=np.uint64)
    r = lib.spec_run(C.byref(s), k, timeout, power.ctypes.data_as(C.c_void_p))
    return r, power


def test_a_run_returns_64_bit_powers(lib, core):
    c = core()
    r, s = attach(lib, c)
    assert r == 0
    status, power = run(lib, s, k=4)
    assert status == 2 and c.log2 == 4, "AVG_LOG2 has to be written before the start"
    assert (power == SPECTRA[0]).all()
    assert s.count == 1, "the run did not use the interrupt"


def test_every_run_returns_its_own_result(lib, core):
    """`done` of the last run is still high when the next one starts, and so is the interrupt."""
    c = core()
    _, s = attach(lib, c)
    for want in SPECTRA:
        status, power = run(lib, s)
        assert status == 2 and (power == want).all(), "an old result, or none"


def test_the_interrupt_is_switched_on_after_the_start(lib, core):
    """Before the start, the line is still high from the last run, so the interrupt would fire at once."""
    c = core()
    _, s = attach(lib, c)
    run(lib, s)
    after_start = []

    def look():
        waiting = c.get(regs.CTRL) & regs.CTRL_START        # written, and the core has not seen it yet
        after_start.append(bool(waiting) or c.starts == 2)
    hook = C.CFUNCTYPE(None)(look)
    door = C.c_void_p.in_dll(lib, "door")
    door.value = C.cast(hook, C.c_void_p).value
    try:
        run(lib, s)
    finally:
        door.value = None
    assert after_start, "the interrupt was never switched on"
    assert all(after_start), "the interrupt was switched on before the start"


def test_an_interrupt_without_a_result_is_not_a_result(lib, core):
    c = core(stray=True)
    _, s = attach(lib, c)
    for n, want in enumerate(SPECTRA, 1):
        status, power = run(lib, s)
        assert status == 2 and (power == want).all(), "woken by an interrupt, and nobody looked at `done`"
        assert s.count == 2 * n, "the interrupt has to be switched on again after the wrong one"


def test_too_many_averages_are_refused(lib, core):
    c = core()
    _, s = attach(lib, c)
    assert run(lib, s, k=17)[0] == -errno.EINVAL
    assert c.starts == 0, "the run was started all the same"


def test_waiting_costs_no_processor_time(lib, core):
    c = core(run_ms=500)
    _, s = attach(lib, c)
    before = time.thread_time()                     # of this thread, which is the one that waits
    status, _ = run(lib, s)
    assert status == 2
    assert time.thread_time() - before < 0.02, "spec_run() kept a processor core busy while it waited"


def test_an_interrupt_that_never_comes_is_a_timeout(lib, core):
    c = core(irq=False)
    _, s = attach(lib, c)
    begin = time.monotonic()
    r, _ = run(lib, s, timeout=200)
    assert r == -errno.ETIMEDOUT, "with a wrong interrupt number this has to fail, not poll its way through"
    assert 0.15 < time.monotonic() - begin < 1.5


def test_gap_and_overflow_reach_the_caller(lib, core):
    c = core(flags=0b1100)
    _, s = attach(lib, c)
    assert run(lib, s)[0] == 0b1110


def test_a_window_that_is_too_small_is_refused(lib, core):
    assert attach(lib, core(), size=0x1000)[0] == -errno.ENOSPC


def test_something_else_at_the_address(lib, core):
    c = core()
    c.put(0, 0)
    assert attach(lib, c)[0] == -errno.ENXIO


def test_the_device_is_found_by_name(lib, core, tmp_path):
    c = core()
    for n, (name, size) in enumerate([("axi-pmon", 0x1000), ("spectrum2@b0000000", 0x10000), ("spectrum@a0000000", 0x10000)]):
        maps = tmp_path / f"sys/uio{n}/maps/map0"
        maps.mkdir(parents=True)
        (tmp_path / f"sys/uio{n}/name").write_text(name + "\n")
        (maps / "size").write_text(f"0x{size:016x}\n")
    (tmp_path / "dev").mkdir()
    (tmp_path / "dev/uio2").symlink_to(c.path)
    s = Spec()
    args = [str(tmp_path / "sys").encode(), str(tmp_path / "dev").encode()]
    assert lib.spec_open(C.byref(s), b"spectrum", *args) == 0
    lib.spec_close(C.byref(s))
    assert lib.spec_open(C.byref(s), b"spectrometer", *args) == -errno.ENODEV
