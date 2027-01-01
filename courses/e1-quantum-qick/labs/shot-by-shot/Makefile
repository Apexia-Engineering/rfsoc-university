# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# E1 module 1: what a qubit experiment looks like, one shot at a time. `make run`, then `make test`.
# This lab also runs the tests of the simulated bench itself, which every later lab uses.
TESTS = tests ../simboard/tests
include ../lab.mk

.PHONY: run
run:
	$(PYTHON) shot_by_shot.py
