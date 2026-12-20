# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S4 smoke test: a tone from each RF-DAC, looped back by cable, checked on every RF-ADC.
#   make test       the checks on the analysis and the pass or fail logic (no board; CI runs it)
#   make simulate   the whole smoke test on simulated captures (no board)
#   make board      the smoke test on the board this runs on (PYNQ image, as root)
#   make clean

PYTHON ?= python3

.PHONY: test simulate board clean

test:
	$(PYTHON) -m pytest -q tests
	$(PYTHON) smoke_test.py --simulate > build-simulate.txt
	@# Module 8 quotes this line. If it changes, update the lesson.
	grep -q "PASS: loopback pairs DAC 0 -> ADC 2, DAC 1 -> ADC 3" build-simulate.txt
	@rm -f build-simulate.txt

simulate:
	$(PYTHON) smoke_test.py --simulate

board:
	$(PYTHON) smoke_test.py --board

clean:
	rm -rf build-simulate.txt __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
