# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The five versions of the filter that module 6 compares."""
from __future__ import annotations

PKG = "../golden-model/export/fir_coefs_pkg.sv"

# name: (sources, samples per clock in, how many samples to simulate)
DESIGNS: dict[str, tuple[list[str], int, int]] = {
    "fir_serial": ([PKG, "fir_serial.sv"], 1, 320),
    "fir_direct": ([PKG, "fir_direct.sv"], 1, 0),
    "fir_pipe": ([PKG, "../verify/rtl/fir_pipe.sv"], 1, 0),
    "fir_sym": ([PKG, "fir_sym.sv"], 1, 0),
    "fir_par4": ([PKG, "fir_core.sv", "fir_par4.sv"], 4, 0),
}
