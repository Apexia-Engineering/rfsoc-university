# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 8: the filter of module 4 by hand, from Amaranth and as C++ for HLS.
#   make test        check your work/smooth3.cpp, then the two RTL versions
#   make csim        your C++ filter on the eight samples, and nothing else
#   make amaranth    write rtl/smooth3_amaranth.v again (needs amaranth and amaranth-yosys)
#   make resources   compare the hand-written and the generated version with Yosys
CHECK_HDL := sv
STARTER_HDL := sv
include ../lab.mk

CXX := g++

.PHONY: csim amaranth resources

csim:
	@mkdir -p build
	@$(CXX) -std=c++14 -Wall -Wextra -Wno-unknown-pragmas -Wno-unused-label -Ihls work/smooth3.cpp hls/tb_smooth3.cpp -o build/csim
	@./build/csim || true

amaranth:
	$(PYTHON) amaranth/smooth3.py > build/smooth3_amaranth.v && mv build/smooth3_amaranth.v rtl/

resources:
	$(PYTHON) resources.py
