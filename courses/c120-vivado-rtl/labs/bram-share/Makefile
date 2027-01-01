# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 3. You edit rtl/conj_worker.vhd or rtl/conj_worker.sv.
#   make faults      what a memory test reads back when something is wired wrong, fault by fault
#   make spectrum    what the result looks like when the words are right and when they are not
#   make test, make solution, make check, make clean: see ../c120lab.mk
include ../c120lab.mk

.PHONY: faults spectrum
faults:
	$(PYTHON) faults.py
spectrum:
	$(PYTHON) spectrum.py
