# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 16: VUnit runs every test case of rtl/tb_fifo.vhd at two depths.
#   make test       your testbench
#   make solution   the reference testbench
#   make check      CI: the reference passes, the starter does not
#   make clean

PYTHON ?= python3

.PHONY: test solution check clean

test:
	F2_SRC=rtl $(PYTHON) run.py --output-path build/vunit

solution:
	F2_SRC=solution $(PYTHON) run.py --output-path build/vunit-solution

check: solution
	@if F2_SRC=rtl $(PYTHON) run.py --output-path build/vunit-starter > /dev/null 2>&1; then \
	  echo "check: the starter testbench passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter testbench fails, as it should"; fi

clean:
	rm -rf build vunit_out
