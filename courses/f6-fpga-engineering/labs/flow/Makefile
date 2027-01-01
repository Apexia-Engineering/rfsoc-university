# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 1: peak_meter through every stage of a build, on free tools.
#   make flow            read, synthesize, time and judge (add HDL=sv for SystemVerilog)
#   make test            simulation, then the flow, then the flow with its clock taken away
include ../lab.mk

.PHONY: flow
flow:
	F6_SRC=rtl F6_HDL=$(HDL) $(PYTHON) flow.py
