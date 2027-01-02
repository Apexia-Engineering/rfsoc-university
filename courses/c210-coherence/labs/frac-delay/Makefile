# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 210 module 4: fractional delay and equalization, bit for bit the same as the Python model.
# Given: cfir (complex taps you can reload) and the Farrow branch filters.
# Complete rtl/farrow_horner.vhd or rtl/farrow_horner.sv.
#   python3 fd.py            error of each filter design against its length
#   python3 fd.py --write    rewrite rtl/farrow_pkg.vhd and .sv
#   python3 equalize.py      one channel with a delay, a tilt and a phase, before and after
LINT_EXTRA := -y rtl
include ../lab.mk
