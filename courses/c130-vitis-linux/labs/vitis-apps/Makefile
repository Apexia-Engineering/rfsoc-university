# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 modules 2 to 6: build the programs for the board with Vitis.
#   make test                     build all five. The XSAs come from the Vivado labs named below
#   make hello                    build one of them: hello, blink, dma, ticker or rf
#   make hello SRC=app            with the file you wrote
#   make run PROGRAM=hello BIT=.../gpio_blinky_top.bit
#   make clean
VITIS  ?= vitis
SRC    ?= solution
SERVER ?= localhost:3121
LABS120 := ../../../c120-vivado-rtl/labs

XSA_hello  ?= $(LABS120)/gpio-blinky-vivado/build/gpio_blinky_top.xsa
XSA_blink  ?= $(XSA_hello)
XSA_dma    ?= ../dma-loop-vivado/build/dma_loop_wrapper.xsa
XSA_ticker ?= $(XSA_dma)
XSA_rf     ?= $(LABS120)/rf-build/build/rf.xsa
PROGRAMS   := hello blink dma ticker rf

.PHONY: test $(PROGRAMS) run clean
test: $(PROGRAMS)
$(PROGRAMS):
	$(VITIS) -s build.py $@ --xsa $(XSA_$@) --src $(SRC)
run:
	$(VITIS) -s run.py $(PROGRAM) --bit $(BIT) --server $(SERVER)
clean:
	rm -rf build __pycache__ tests/__pycache__
