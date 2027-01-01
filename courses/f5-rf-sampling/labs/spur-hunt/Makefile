# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F5 module 5: find out what makes each line in a spectrum. No board needed.
#   make test    the lab's checks (CI runs it)
#   make hunt    the table of lines, without the answers

PYTHON ?= python3

.PHONY: test hunt clean

test:
	$(PYTHON) -m pytest -q tests

hunt:
	$(PYTHON) spur_hunt.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache ../__pycache__
