# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 9, the capstone: an FM broadcast receiver from NumPy to RTL.
#   make golden             run the receiver in integers and in floating point, and measure the audio
#   make test BLOCK=fir     one block at a time: mixer, fir, disc, deemph, then chain
#   make test               every block, then the chain
#   make full               40 ms of radio through your RTL, and the audio measured
#   make listen             listen.wav: a short tune through the golden receiver
#   make tables             rewrite the ROM contents in tables/
BLOCK ?=
export BLOCK
STARTER_HDL := sv
CLEAN_EXTRA := listen.wav
include ../lab.mk

.PHONY: golden full listen tables

golden:
	$(PYTHON) golden.py

full:
	@$(PYTHON) run_full.py | grep -E "^(RTL|[0-9]+ Hz)|Error|differ"

listen:
	$(PYTHON) golden.py --listen

tables:
	$(PYTHON) golden.py --tables
