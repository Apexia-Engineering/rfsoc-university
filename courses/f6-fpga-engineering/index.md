---
title: "F6 · FPGA engineering: flow, clocks, timing, CDC and I/O"
sidebar_position: 0
description: "The engineering between HDL and a working bitstream, on Vivado and Zynq UltraScale+."
image: /img/social/f6.png
---

Code that simulates is half the job. This course is the other half: turning it into a design that meets timing, talks to real pins, crosses between clocks safely, and works on the board every time it is switched on.

<CourseMeta id="f6-fpga-engineering" />

## What you can do at the end

- Run the whole build from one script, and say after each step whether to go on.
- Write constraints that are complete, and notice when they are not.
- Read a timing report and tell, from a few numbers, whether the cure is in the code, in the constraints or in the clocks.
- Move a bit, a bus and a stream between two clocks without losing data.
- Connect to a slow chip on two wires and to a fast one on a source-synchronous bus.
- Look at a number, such as 4 ns of slack or 85 % of the LUTs, and know whether to believe it, check it or reject it.

It is written for engineers who can already write a clocked process in VHDL or Verilog, from [F1](../f1-verilog/index.md), [F2](../f2-vhdl/index.md) or elsewhere, and have not yet taken a design to hardware. Clocks, timing, clock domain crossing and resets are also the usual topics of an FPGA job interview, and every module ends with a question to practise on.

## Two ways through

**With free tools.** Every idea has a lab that runs without a license and without a board. GHDL and Icarus simulate, Yosys synthesizes to real UltraScale+ cells, and a small timing analyzer written for this course reads the result and reports slack with the same arithmetic as Vivado. Its delays are teaching numbers, and its reports say so.

**With Vivado.** The same designs build in Vivado from Tcl scripts in `labs/vivado-build`, for a small part that the no-cost license tier covers, or for an RFSoC if your license allows it. [S2](../s2-vivado-vitis/index.md) covers installing and licensing.

## Set up

You need the S1 toolchain and one more Python package, a version of Yosys that runs wherever Python does:

```bash
cd ~/rfsoc-university
source .venv/bin/activate
pip install yowasp-yosys
```

Then each lab works the same way. Most come in both languages:

```bash
cd courses/f6-fpga-engineering/labs/pipeline
make test            # VHDL
make test HDL=sv     # SystemVerilog
make solution        # the same tests on the reference answer
```

Edit the files in `rtl/`. The reference answers are in `solution/`; the tests accept any design that does the job, not only ours. One synthesis run takes some seconds, and longer on a busy machine.

## Modules

Modules 1 to 8 take one block from source code to a clean timing report. Modules 9 to 16 add what real designs bring with them: several clocks, pins, resets and configuration. Take the first eight in order.

<ModuleList id="f6-fpga-engineering" />

**Recommended companion:** *FPGAs with VHDL: First Steps* by Helen DeBlumont, a free book on getting from VHDL to a working FPGA. This course is written independently from AMD's documentation and first principles.

:::note[Status]
**In review.** The labs marked for simulation pass in the course's free toolchain, every timing puzzle is proved by a simulator, and the numbers in the lessons come from those labs, from AMD's documents or from published designs, each named on its page. **Nothing here has been run in Vivado or on a board yet**: the Vivado scripts are written from AMD's documentation, and those pages say so at the top. No engineer outside the team has worked through the course so far. If you run a step, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
