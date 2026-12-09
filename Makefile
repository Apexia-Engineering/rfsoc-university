# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# RFSoC University: top-level tasks.
#   make catalog    validate catalog.yaml and courses/, generate stubs, export site data
#   make labs       run every lab whose lab.yaml says `ci: sim`
#   make waves      check every timing puzzle against GHDL, Icarus and the site's grader
#   make site-dev   live preview of the site at http://localhost:3000
#   make site       production build into site/build
#   make reuse      check that every file declares its license

PYTHON ?= python3

.PHONY: catalog labs waves site site-dev reuse

catalog:
	$(PYTHON) tools/catalog.py all

labs:
	$(PYTHON) tools/run_labs.py --ci sim

waves:
	$(PYTHON) tools/check_waves.py

site: catalog
	cd site && npm ci && npm run build

site-dev: catalog
	cd site && npm install && npm run start

reuse:
	reuse lint
