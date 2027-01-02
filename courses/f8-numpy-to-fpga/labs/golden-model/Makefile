# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 2: write the golden model, then freeze it.
#   make test      check your work/golden.py
#   make freeze    write vectors/ and export/ from the reference model
#   make verify    regenerate the vectors and compare with the frozen files
include ../lab.mk

.PHONY: freeze verify

freeze:
	$(PYTHON) make_vectors.py

verify:
	$(PYTHON) make_vectors.py --check

check: verify
