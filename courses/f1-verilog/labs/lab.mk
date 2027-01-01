# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F1 labs. A lab's Makefile names its top module and includes this.
#   make test       run the tests on your design (the files in rtl/), on Icarus Verilog
#   make compile    only compile your files with Icarus, so its errors are easy to read
#   make lint       ask Verilator what looks wrong in your files
#   make cost       synthesize your files with Yosys and count LUTs, flip-flops and latches
#   make waves      run the tests and keep a waveform (build/rtl/<top>/<top>.fst)
#   make solution   run the same tests on the reference answer in solution/
#   make check      CI: the solution passes and lints clean, and the untouched starter fails
#   make clean
#
# A lab may set, before the include:
#   TOP    the module the lab is about             default: the first file in rtl/
#   TOPS   every module to lint and cost           default: each .sv file in rtl/ that is not a package
#   PKGS   package files, in order, by file name   default: none   (PKGS := uart_pkg.sv)
#   VFLAGS extra Verilator lint flags              default: none   (VFLAGS := -Wno-UNUSEDPARAM)

PYTHON ?= python3
PKGS   ?=
VFLAGS ?=
TOP    ?= $(basename $(notdir $(firstword $(wildcard rtl/*.sv))))
TOPS   ?= $(filter-out $(basename $(PKGS)),$(basename $(notdir $(wildcard rtl/*.sv))))
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

F1LAB = $(PYTHON) -m f1lab
ARGS  = --pkgs "$(PKGS)" $(TOPS)

.PHONY: test compile lint cost waves solution check clean

test:
	F1_SRC=rtl $(PYTHON) -m pytest -q tests

compile:
	@F1_SRC=rtl $(F1LAB) compile $(ARGS)

lint:
	@F1_SRC=rtl $(F1LAB) lint --flags="$(VFLAGS)" $(ARGS)

cost:
	@F1_SRC=rtl $(F1LAB) cost $(ARGS)

waves:
	F1_SRC=rtl F1_WAVES=1 $(PYTHON) -m pytest -q tests; find build/rtl -name '*.fst'

solution:
	F1_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@F1_SRC=solution $(F1LAB) lint --flags="$(VFLAGS)" $(ARGS)
	@mkdir -p build
	@if [ -d solution ]; then \
	  if F1_SRC=rtl $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	    echo "check: the starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	  else echo "check: the starter in rtl/ fails, as it should"; fi; \
	fi

clean:
	rm -rf build sim_build obj_dir results.xml tests/__pycache__ .pytest_cache tests/.pytest_cache
