# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 3: guess what each circuit costs before the tool tells you.
#   make score   compare guesses.txt with Yosys
#   make weigh   print every cost (the answers)
#   make test    CI: the lesson's numbers still hold
#   make clean
PYTHON ?= python3
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test score weigh lint clean
test:
	@$(PYTHON) weigh.py --test
score:
	@$(PYTHON) weigh.py --score
weigh:
	@$(PYTHON) weigh.py
clean:
	rm -rf build __pycache__
