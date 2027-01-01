---
title: "F7 · FPGA and Zynq UltraScale+ building blocks"
sidebar_position: 0
description: "What the parts of an RFSoC are, how to get each one from your code, what it costs, and how to tell from a report that you got it: LUTs, block RAM, DSP slices, clocks, FIFOs, AXI, DMA and DDR."
image: /img/social/f7.png
---

An RFSoC design is built from a small number of parts: LUTs, memories, DSP slices, clocks, FIFOs and the AXI connections between them. This course takes them one at a time. For each part you learn what it is for, how to get one, what it costs, and the quick check that tells you whether you got what you meant.

At the end you can read somebody's block diagram and say roughly how much of the chip it takes, before any tool has run. You can also open a utilization report and go straight to the line that is wrong. That skill is what this course is really about: knowing the left and right limits of a result.

<CourseMeta id="f7-building-blocks" />

## Who it is for

You have written some VHDL or Verilog, in [F1](../f1-verilog/index.md), [F2](../f2-vhdl/index.md) or at work, and want to know what the tools make of it. Engineers who come from software or from another FPGA family can start here too. Every design comes in both languages, and the page remembers which one you chose.

## Modules

<ModuleList id="f7-building-blocks" />

Modules 1 to 7 are the parts inside the programmable logic. Modules 8 to 16 connect them to each other, to memory, to the processor and to the outside world. They build on each other in that order, but each page also works alone when you need to look something up.

**You need:** the free simulators from [S1](../s1-free-sim-tools/index.md), and Python 3. To count resources yourself, add one package to the course's virtual environment: `pip install yowasp-yosys`. No board and no Vivado license are required.

:::note[Status]
**In review.** What was checked: every lab runs in simulation, in GHDL and Icarus Verilog, and each exercise has been seen to fail before it is solved. Every number about the chip comes from an AMD document named at the foot of its page, or is worked out on the page. Resource counts come from Yosys, an open synthesizer, and are printed beside the counts by hand. For memories and DSP slices they agree, and for plain logic they can differ. What was **not** checked: nothing here has been run in Vivado or on a board yet, so the Vivado commands, macro templates and attributes are written from AMD's documentation. Pages with such steps say *tool run pending* at the top. No engineer outside the project has read the course through yet. If you find a mistake, [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new).
:::
