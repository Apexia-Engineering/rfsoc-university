# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 16: the closing lab. The hardware is wired; write the driver in sw/driver.py.
#   make test              your driver, on the reference blocks
#   make test PARTS=rtl    your driver, on the blocks you wrote in the earlier labs
#   make length            how long a capture can be before beats are lost
TOP := pl_system
PARTS ?= solution
export F7_PARTS := $(PARTS)
include ../lab.mk

.PHONY: length
length:
	@$(PYTHON) length.py
