# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University: top-level tasks.
#   make doctor     check this machine's free toolchain (S1)
#   make catalog    validate catalog.yaml and courses/, generate stubs, export site data
#   make lessons    check every lesson's exercises, limits, links and front matter
#   make labs       run every lab whose lab.yaml says `ci: sim`
#   make style      check VHDL style with VSG and lint Verilog with Verilator
#   make waves      check every timing puzzle against GHDL, Icarus and the site's grader
#   make site-dev   live preview of the site at http://localhost:3000
#   make site       production build into site/build
#   make reuse      check that every file declares its license

PYTHON ?= python3

catalog-registry = $(PYTHON) tools/registry.py export

.PHONY: lessons doctor catalog labs style waves site site-dev reuse

doctor:
	$(PYTHON) tools/doctor.py

catalog:
	$(PYTHON) tools/catalog.py all
	$(catalog-registry)

lessons:
	node site/scripts/check-lessons.mjs --all
	node site/scripts/test-explorers.mjs

labs:
	$(PYTHON) tools/run_labs.py --ci sim

# These files are wrong on purpose: S1 module 5 and F2 module 2 have learners fix them.
STYLE_SKIP := courses/s1-free-sim-tools/labs/lint-and-style/rtl/messy.vhd courses/s1-free-sim-tools/labs/lint-and-style/rtl/lint_me.v \
              courses/f2-vhdl/labs/fix-the-errors/rtl/parity_check.vhd
VHDL_SRC   := $(filter-out $(STYLE_SKIP),$(shell find courses -name '*.vhd' -not -path '*/build/*' | sort))
VLOG_SRC   := $(filter-out $(STYLE_SKIP),$(shell find courses -path '*/rtl/*.v' -not -path '*/build/*' | sort))

style:
	vsg -c vsg.yaml -f $(VHDL_SRC)
	for f in $(VLOG_SRC); do verilator --lint-only -Wall $$f || exit 1; done

waves:
	$(PYTHON) tools/check_waves.py

site: catalog
	cd site && npm ci && npm run build

site-dev: catalog
	cd site && npm install && npm run start

reuse:
	reuse lint
