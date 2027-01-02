# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F3 module 7: many seeds, one rare bug, and a workflow that runs it all on every push.
#   make test       200 seeds on your design in rtl/, at depth 16
#   make thousand   1,000 seeds
#   make replay SEED=7   one seed again, with a waveform
#   make depths     the same traffic at depths 4, 8, 16 and 64
#   make pipe       what CI sees when a failing test is piped into tee
#   make solution   the fixed design, at three depths
#   make check      CI: the fixed design passes, and the one in rtl/ fails
#   make clean

PYTHON  ?= python3
SEED    ?= 7
REGRESS := $(PYTHON) regress.py

.PHONY: test thousand replay depths pipe solution check clean

test:
	@$(REGRESS)

thousand:
	@$(REGRESS) --seeds 1:1000

replay:
	@$(REGRESS) --seed $(SEED) --waves

depths:
	@$(REGRESS) --depth 4 8 16 64 --show 1

pipe:
	@ci/pipe.sh

solution:
	@$(REGRESS) --rtl solution --depth 4 16 64

check: solution pipe
	@if $(REGRESS) --seeds 1:40; then echo "check: the bug in rtl/ was not found in 40 seeds"; exit 1; \
	else echo "check: the design in rtl/ fails, as it should"; fi

clean:
	@rm -rf build vunit_out __pycache__ */__pycache__ ../__pycache__
