# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Compile and run the C++ of a course 140 lab with an ordinary g++.

Each lab keeps the files you edit in src/, the test benches in tb/, and, when the lab is
an exercise, the reference answers in solution/. A test calls it like this:

    import hlslab
    run = hlslab.build(__file__, ["energy.cpp", "tb_energy.cpp"])
    out = run()                 # a CompletedProcess: returncode, stdout, stderr

With H140_SRC=solution (make solution) the files in solution/ take the place of the files
of the same name in src/. The ap_int and ap_fixed headers are AMD's, fetched once by
get_headers.py. With HLS_INCLUDE set to the include folder of a Vitis installation, those
headers are used instead, hls_stream.h included, except where a lab asks for STREAM_BOUNDED.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

import get_headers

LABS = Path(__file__).resolve().parent
CXX = os.environ.get("CXX", "g++")
FLAGS = ["-std=c++14", "-O1", "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-Wno-unused-label"]


def lab_of(test_file: str | Path) -> Path:
    here = Path(test_file).resolve().parent
    return here.parent if here.name in ("tests", "tb", "src", "solution") else here


def code(lab: Path) -> Path:
    """The folder to compile from: src/, or a copy of it with the files of solution/ laid over it.

    The copy is needed because #include "x.h" always looks beside the including file first."""
    which = os.environ.get("H140_SRC", "src")
    if which == "src" or not (lab / which).is_dir():
        return lab / "src"
    merged = lab / "build" / f"{which}-code"
    merged.mkdir(parents=True, exist_ok=True)
    for path in [*(lab / "src").glob("*.*"), *(lab / which).glob("*.*")]:
        text = path.read_bytes()
        target = merged / path.name
        if not target.exists() or target.read_bytes() != text:
            target.write_bytes(text)
    return merged


def source(lab: Path, name: str) -> Path:
    for path in (code(lab) / name, lab / "tb" / name, lab / name):
        if path.is_file():
            return path
    raise FileNotFoundError(f"{name} is in none of src/, tb/ in {lab.name}")


def includes(lab: Path, bounded: bool = False) -> list[str]:
    own = [f"-I{d}" for d in (code(lab), lab / "tb") if d.is_dir()]
    vitis = os.environ.get("HLS_INCLUDE")
    if vitis and not bounded:
        return own + ["-isystem", vitis]
    # Streams with a real depth (STREAM_BOUNDED, module 5) exist only in our own hls_stream.h.
    # -isystem keeps the compiler quiet about style in headers that are not ours.
    return own + ["-isystem", str(LABS / "include"), "-isystem", str(get_headers.folder())]


def build(test_file: str | Path, sources: list[str], defines: dict[str, object] | None = None, flags: list[str] | None = None):
    """Compile `sources` and return a function that runs the result."""
    lab = lab_of(test_file)
    files = [source(lab, s) for s in sources]
    opts = [f"-D{k}" if v is True else f"-D{k}={v}" for k, v in (defines or {}).items()] + (flags or [])
    key = hashlib.sha256("\0".join([*map(str, files), *opts]).encode()).hexdigest()[:10]
    exe = lab / "build" / os.environ.get("H140_SRC", "src") / f"{Path(sources[-1]).stem}-{key}"
    exe.parent.mkdir(parents=True, exist_ok=True)
    cmd = [CXX, *FLAGS, *includes(lab, "STREAM_BOUNDED" in (defines or {})), *opts, *map(str, files), "-o", str(exe), "-pthread"]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"g++ says:\n{done.stderr[:4000]}")

    def run(*args: object, timeout: float = 60) -> subprocess.CompletedProcess:
        return subprocess.run([str(exe), *map(str, args)], capture_output=True, text=True, timeout=timeout, cwd=exe.parent)

    return run
