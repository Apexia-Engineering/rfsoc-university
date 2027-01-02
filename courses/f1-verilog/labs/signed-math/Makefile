# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 5: an average and a gain, with signs, rounding and saturation.
#   make signs    ten small expressions that surprise people (tb/tb_signs.sv)
#   make errors   truncation against rounding, in NumPy (gain_model.py)
TOP := gain
include ../lab.mk

.PHONY: signs errors
signs:
	@mkdir -p build
	@iverilog -g2012 -o build/signs.vvp tb/tb_signs.sv && vvp -n build/signs.vvp | grep -v finish

errors:
	@$(PYTHON) gain_model.py
