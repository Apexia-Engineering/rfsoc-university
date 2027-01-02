# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# F3 module 4. The common targets are described in ../lab.mk. This lab adds:
#   make report    your coverage table, from the last `make test`
#   make odds      one rare bug, 200 seeds: how many of them find it? Add N=100000 for more vectors
#   make codecov   line coverage of a small design with a bug in it, measured by Verilator
include ../lab.mk

.PHONY: report odds codecov
report:
	@sed -n '/vectors checked/,/^ *[0-9.]*ns/p' build/tests/cmult/$(HDL)/good/sim.log | sed '$$d'

odds:
	@N=$(or $(N),10000) odds/odds.sh

codecov:
	@codecov/run.sh

check: odds codecov
