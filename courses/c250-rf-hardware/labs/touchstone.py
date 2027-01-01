# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small Touchstone (.sNp) reader and writer, version 1 files, S-parameters only. Needs NumPy.

    net = read("filter.s2p")
    net.f            frequency in Hz, shape (points,)
    net.s            complex S-parameters, shape (points, ports, ports): net.s[:, 1, 0] is S21
    net.z0           reference impedance in ohms

The traps of the format, all handled here:
  - the option line (# GHz S MA R 50) sets the unit, the number format and the impedance, and
    every part of it is optional: with nothing given it means GHz, S, MA, 50 ohms;
  - a two-port file lists S11 S21 S12 S22. Three ports or more go row by row: S11 S12 S13 ...;
  - a matrix may be wrapped over several lines;
  - a two-port file may end with noise data, which starts where the frequency steps backwards.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

UNIT = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}


@dataclass
class Network:
    f: np.ndarray
    s: np.ndarray
    z0: float = 50.0

    def at(self, hz: float) -> np.ndarray:
        """The S matrix at the measured point nearest to hz."""
        return self.s[int(np.argmin(np.abs(self.f - hz)))]


def _pair(a, b, fmt):
    """Two columns of the file as one complex number: RI, MA (magnitude, degrees) or DB."""
    if fmt == "RI":
        return a + 1j * b
    mag = 10 ** (a / 20) if fmt == "DB" else a
    return mag * np.exp(1j * np.deg2rad(b))


def read(path) -> Network:
    path = Path(path)
    m = re.fullmatch(r"\.s(\d+)p", path.suffix.lower())
    if not m:
        raise ValueError(f"{path.name}: the extension should be .s1p, .s2p, .s3p ...")
    ports = int(m[1])
    unit, fmt, z0, seen = 1e9, "MA", 50.0, False
    rows: list[float] = []
    for line in path.read_text(encoding="latin-1").splitlines():
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            if seen:                    # only the first option line counts
                continue
            seen = True
            words = line[1:].upper().split()
            for i, w in enumerate(words):
                if w in UNIT:
                    unit = UNIT[w]
                elif w in ("RI", "MA", "DB"):
                    fmt = w
                elif w == "R":
                    z0 = float(words[i + 1])
                elif w in ("Y", "Z", "G", "H"):
                    raise ValueError(f"{path.name}: holds {w}-parameters, not S")
            continue
        if line.startswith("["):
            raise ValueError(f"{path.name}: a version 2 file, which this reader does not handle")
        rows += [float(x) for x in line.split()]
    width = 1 + 2 * ports * ports
    f, s = [], []
    for i in range(0, len(rows) - width + 1, width):
        hz = rows[i] * unit
        if f and hz <= f[-1]:           # the noise block of a two-port file starts here
            break
        v = np.array(rows[i + 1: i + width]).reshape(-1, 2)
        mat = _pair(v[:, 0], v[:, 1], fmt).reshape(ports, ports)
        f.append(hz)
        s.append(mat.T if ports == 2 else mat)
    if not f:
        raise ValueError(f"{path.name}: no data")
    return Network(np.array(f), np.array(s), z0)


def write(path, net: Network, fmt: str = "DB", comments: tuple[str, ...] = ()) -> None:
    """Write a version 1 file. Comments go at the top: say what the file is and where it came from."""
    def pair(z):
        if fmt == "RI":
            return z.real, z.imag
        mag = abs(z)
        return (20 * np.log10(mag + 1e-300) if fmt == "DB" else mag), np.rad2deg(np.angle(z))

    ports = net.s.shape[1]
    out = [f"! {c}" for c in comments] + [f"# MHz S {fmt} R {net.z0:g}"]
    for hz, mat in zip(net.f, net.s):
        mat = mat.T if ports == 2 else mat
        cells = [" ".join("%.5f %.4f" % pair(z) for z in row) for row in mat]
        if ports <= 2:
            out.append(f"{hz / 1e6:.3f} " + " ".join(cells))
        else:
            out.append(f"{hz / 1e6:.3f} " + cells[0])
            out += ["  " + c for c in cells[1:]]
    Path(path).write_text("\n".join(out) + "\n", encoding="ascii")
