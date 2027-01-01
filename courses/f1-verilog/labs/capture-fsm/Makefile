# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 6: finish the state machine of capture_ctrl.
#   make moves   which state changes did each test exercise? (SRC=solution: with the reference)
TOP := capture_ctrl
SRC ?= rtl
include ../lab.mk

.PHONY: moves
moves:
	@F1_SRC=$(SRC) $(PYTHON) -m pytest -q -s tests 2>&1 | grep -E 'running|->|(passed|failed)$$' | sed -E 's/.*(running|test_capture_fsm)/\1/; s/^ +/    /'
