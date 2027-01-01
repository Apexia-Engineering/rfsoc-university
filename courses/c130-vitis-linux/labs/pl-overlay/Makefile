# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 8: a device tree overlay for your PL design. Needs dtc: apt install device-tree-compiler
#   make test       compile dts/pl.dtso, apply it to the base tree, and check the result
#   make solution   the same with the reference answer
#   make show       print the merged tree, the way the kernel sees it
#   make check      CI: the solution passes, the starter fails, and the checker finds each fault
#   make clean
#
# Without dtc, `make check` uses the compiled copies in fixtures/, so CI still tests the checker.

PYTHON ?= python3
DTC    ?= dtc
HAVE   := $(shell command -v $(DTC) 2>/dev/null)

.PHONY: test solution show check fixtures clean need-dtc

need-dtc:
	@test -n "$(HAVE)" || { echo "dtc not found: sudo apt install device-tree-compiler"; exit 1; }

# The overlay keeps its symbols (-@), and so does the base, or fdtoverlay cannot find &amba_pl.
build/%.dtb: FORCE
	@mkdir -p build
	$(DTC) -@ -I dts -O dtb -o build/base.dtb dts/base.dts
	$(DTC) -@ -I dts -O dtb -o build/$*.dtbo $(SRC)/pl.dtso
	fdtoverlay -i build/base.dtb -o $@ build/$*.dtbo

test: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb
	$(PYTHON) pl_check.py build/board.dtb design.json

solution: need-dtc
	@$(MAKE) --no-print-directory SRC=solution build/solution.dtb
	$(PYTHON) pl_check.py build/solution.dtb design.json

show: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb >/dev/null
	$(DTC) -q -I dtb -O dts build/board.dtb

ifneq ($(HAVE),)
check: solution
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb >/dev/null
	@if $(PYTHON) pl_check.py build/board.dtb design.json > build/starter.txt; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi
	@cmp build/solution.dtb fixtures/solution.dtb && cmp build/board.dtb fixtures/starter.dtb \
	  || { echo "check: fixtures/ is out of date: run make fixtures"; exit 1; }
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
else
check:
	@echo "check: no dtc here, so testing the checker on the compiled copies in fixtures/"
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
endif

fixtures: need-dtc
	@$(MAKE) --no-print-directory SRC=dts build/board.dtb >/dev/null
	@$(MAKE) --no-print-directory SRC=solution build/solution.dtb >/dev/null
	cp build/board.dtb fixtures/starter.dtb
	cp build/solution.dtb fixtures/solution.dtb

FORCE:

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache
