# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140: the kernels of modules 1, 3 and 5 through Vitis HLS, for the RFSoC 4x2's part.
#   make csim    K=energy    C simulation, with the tool's own compiler and headers
#   make csynth  K=energy    C++ to RTL, and the synthesis report
#   make cosim   K=energy    the RTL against the same test bench
#   make impl    K=energy    Vivado place and route: the real clock and the real resources
#   make reports K=energy    list the reports that exist
#   make test                all of it for all three kernels, on the reference answers
# K is energy, gain or remove_mean. SRC=solution takes the reference answer instead of your code.
#
# Run it from a shell with Vitis on the PATH (S2). An RFSoC part needs a Vivado license for
# co-simulation and for implementation.

K       ?= energy
SRC     ?= src
KERNELS := energy gain remove_mean
PYTHON  ?= python3
WORK     = build/$(K)/hls
ARGS     = --config $(K).cfg --work_dir $(WORK)

lab_energy      := energy
lab_gain        := axis-gain
lab_remove_mean := stream-depth

.PHONY: sources csim csynth cosim impl reports test clean

# One folder for each kernel: the files of src/, those of solution/ over them, and the test bench.
sources:
	@mkdir -p build/$(K)
	@cp ../$(lab_$(K))/src/*.* ../$(lab_$(K))/tb/*.* build/$(K)/
	@if [ "$(SRC)" = solution ]; then cp ../$(lab_$(K))/solution/*.* build/$(K)/; fi

csim: sources
	vitis-run --mode hls --csim $(ARGS)

csynth: sources
	v++ -c --mode hls $(ARGS)

cosim:
	vitis-run --mode hls --cosim $(ARGS)

impl:
	vitis-run --mode hls --impl $(ARGS)

reports:
	@find $(WORK) -name '*.rpt' | sort

test:
	@for k in $(KERNELS); do for step in csim csynth cosim impl; do \
	  echo "== $$k: $$step"; $(MAKE) --no-print-directory $$step K=$$k SRC=solution || exit 1; done; done

clean:
	rm -rf build *_tcl .Xil
