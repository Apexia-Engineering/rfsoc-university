# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 5: an NCO with a quarter-wave sine table. Write the address folding.
#   make demo     spurs against phase bits, and what dither does, from nco.py
#   make table    write the quarter-wave table again
include ../lab.mk

.PHONY: demo table
demo:
	$(PYTHON) nco.py
table:
	$(PYTHON) nco.py --write
