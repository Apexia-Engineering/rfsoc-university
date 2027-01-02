# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The fake hardware layer: register blocks that behave as their product guides say.
#   make test

PYTHON ?= python3
export PYTHONPATH := $(CURDIR):$(PYTHONPATH)
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test clean

test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests

clean:
	rm -rf __pycache__ */__pycache__ .pytest_cache
