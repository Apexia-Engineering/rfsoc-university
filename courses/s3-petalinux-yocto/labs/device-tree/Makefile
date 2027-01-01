# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 device tree lab (module 3). Needs dtc: sudo apt install device-tree-compiler
#   make test       compile dts/system-user.dtsi on top of the base, then check it
#   make solution   the same with the reference answer
#   make show       print the merged tree, the way the kernel gets it
#   make check      CI: the solution passes and the untouched starter fails
#   make clean
#
# Without dtc, `make check` uses the compiled copies in fixtures/, so CI still tests the checker.

PYTHON ?= python3
DTC    ?= dtc
HAVE   := $(shell command -v $(DTC) 2>/dev/null)

.PHONY: test solution show check clean need-dtc

need-dtc:
	@test -n "$(HAVE)" || { echo "dtc not found: sudo apt install device-tree-compiler"; exit 1; }

build/%.dtb: FORCE
	@mkdir -p build
	cat dts/board-base.dts $(SRC)/system-user.dtsi > build/$*.dts
	$(DTC) -@ -I dts -O dtb -o $@ build/$*.dts

test: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb
	$(PYTHON) dt_check.py build/board.dtb

solution: need-dtc
	@$(MAKE) --no-print-directory SRC=solution build/solution.dtb
	$(PYTHON) dt_check.py build/solution.dtb

show: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb >/dev/null 2>&1
	$(DTC) -q -I dtb -O dts build/board.dtb

ifneq ($(HAVE),)
check: solution
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb 2>/dev/null >/dev/null
	@if $(PYTHON) dt_check.py build/board.dtb > build/starter.txt; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi
	@cmp -s build/solution.dtb fixtures/solution.dtb && cmp -s build/board.dtb fixtures/starter.dtb \
	  || echo "check: note: fixtures/ differs from this build (another dtc version, or run make fixtures)"
	$(PYTHON) -m pytest -q tests
else
check:
	@echo "check: no dtc here, so testing the checker on the compiled copies in fixtures/"
	$(PYTHON) -m pytest -q tests
endif

.PHONY: fixtures
fixtures: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb 2>/dev/null >/dev/null
	@$(MAKE) --no-print-directory SRC=solution build/solution.dtb 2>/dev/null >/dev/null
	cp build/board.dtb fixtures/starter.dtb
	cp build/solution.dtb fixtures/solution.dtb

FORCE:

clean:
	rm -rf build tests/__pycache__ .pytest_cache tests/.pytest_cache ../__pycache__
