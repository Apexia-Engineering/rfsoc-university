# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small 2D field solver, to check the formulas with something that does not use them.

The cross-section is a grid of square cells, each with its own permittivity. Conductors hold their nodes
at a fixed voltage, and every other node settles where the energy is lowest. The energy gives the
capacitance per metre, and with and without dielectric that gives the impedance:

    Z0 = 1 / (c0 * sqrt(C * C_air))

A coarse grid makes a trace look slightly too wide, and the error shrinks in proportion to the cell. So
every answer here is solved twice, with the cell you give and with half of it, and extended to a cell of
zero: 2 * fine - coarse. Dimensions must be whole numbers of cells. Needs NumPy and SciPy.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

C0 = 299_792_458.0
EPS0 = 8.8541878128e-12


def capacitance(eps, fixed, volts):
    """Farads per metre seen by conductors at +-1 V. eps is per cell, fixed and volts are per node."""
    ny, nx = fixed.shape
    idx = np.arange(ny * nx).reshape(ny, nx)
    e = np.pad(eps, 1)                                   # no material outside: no flux leaves the grid
    right = (e[:-1, 1:-1] + e[1:, 1:-1]) / 2             # edge from node (y, x) to (y, x + 1)
    up = (e[1:-1, :-1] + e[1:-1, 1:]) / 2                # edge from node (y, x) to (y + 1, x)
    a = np.concatenate([idx[:, :-1].ravel(), idx[:-1, :].ravel()])
    b = np.concatenate([idx[:, 1:].ravel(), idx[1:, :].ravel()])
    g = np.concatenate([right.ravel(), up.ravel()])
    n = ny * nx
    lap = coo_matrix((np.concatenate([g, g, -g, -g]), (np.concatenate([a, b, a, b]), np.concatenate([a, b, b, a]))), shape=(n, n)).tocsr()
    free = ~fixed.ravel()
    v = volts.ravel().astype(float).copy()
    v[free] = spsolve(lap[free][:, free].tocsc(), -lap[free][:, ~free] @ v[~free])
    return EPS0 * float(v @ (lap @ v))


def _pair(w, s, t, below, above, eb, ea, cell, side, guard_gap=None, open_top=False):
    """(even, odd) impedance, extended to a cell size of zero."""
    for d in (w, s / 2, t, below, above, guard_gap or 0):
        if abs(d / cell - round(d / cell)) > 1e-6:
            raise ValueError(f"{d:g} is not a whole number of {cell:g} cells")
    args = (w, s, t, below, above, eb, ea)
    coarse = _solve(*args, cell, side, guard_gap, open_top)
    fine = _solve(*args, cell / 2, side, guard_gap, open_top)
    return tuple(2 * f - c for c, f in zip(coarse, fine))


def _solve(w, s, t, below, above, eb, ea, cell, side, guard_gap, open_top):
    """Half of the pair is solved: the middle plane is a mirror in both modes."""
    n = lambda d: int(round(d / cell))
    nx, ny = n(s / 2 + w + side), n(below + t + above)
    y0, y1 = n(below), n(below + t)
    x0, x1 = n(s / 2), n(s / 2 + w)
    eps = np.full((ny, nx), float(ea))
    eps[:y0, :] = eb
    fixed = np.zeros((ny + 1, nx + 1), bool)
    volts = np.zeros((ny + 1, nx + 1))
    fixed[0, :] = True
    fixed[-1, :] = not open_top
    fixed[y0: y1 + 1, x0: x1 + 1] = True
    volts[y0: y1 + 1, x0: x1 + 1] = 1.0
    if guard_gap is not None:
        fixed[y0: y1 + 1, n(s / 2 + w + guard_gap):] = True
    z = []
    for odd in (False, True):
        fx = fixed.copy()
        if odd:
            fx[:, 0] = True                              # 0 V on the plane between the two traces
        c, c_air = capacitance(eps, fx, volts), capacitance(np.ones_like(eps), fx, volts)
        z.append(1 / (C0 * math.sqrt(c * c_air)))
    return tuple(z)


def stripline_pair(w, s, above, below, t, er_above, er_below, guard_gap=None, cell=0.2):
    side = max(2 * (above + below + t), (guard_gap or 0) + above + below)
    return _pair(w, s, t, below, above, er_below, er_above, cell, side, guard_gap)


def microstrip_pair(w, s, h, er, t=0.0, cell=0.2, sky=14.0):
    return _pair(w, s, t, h, sky * h, er, 1.0, cell, 12 * h, open_top=True)


def stripline_single(w, b, er, t=0.0, cell=0.1):
    """One trace alone: a pair so far apart that the two modes agree."""
    h = (b - t) / 2
    return float(np.mean(_pair(w, 8 * b, t, h, h, er, er, cell, 4 * b)))


def microstrip_single(w, h, er, cell=0.2):
    return float(np.mean(_pair(w, 24 * h, 0.0, h, 14 * h, er, 1.0, cell, 12 * h, open_top=True)))
