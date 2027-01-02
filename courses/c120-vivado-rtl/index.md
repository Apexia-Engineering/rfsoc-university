---
title: "120 · Vivado and RTL"
sidebar_position: 0
description: "From an empty Vivado project to a working RF data path on the RFSoC 4x2, in VHDL or SystemVerilog: registers, shared memory, clocks, converters, captures, playback and a spectrum analyzer, every step rebuilt by a script."
image: /img/social/c120.png
---

This is the course in which you build the whole thing yourself. You start with an empty Vivado project. At the end, samples from an antenna connector run through your own logic into memory, a waveform from memory runs out of a DAC, and a spectrum analyzer in the logic shows what arrives.

At the end you can:

- build an RFSoC design from text files with one command, and say from its reports whether it may go on a board;
- connect your HDL to the processor through registers, block RAM and DMA, and keep clocks and resets apart;
- set up the RF Data Converter block and the clock chips that feed it, and capture or play samples without losing one;
- close timing at converter speeds, and find the clock crossing that nobody reported;
- look at a strange result and say which part of the design to suspect first.

<CourseMeta id="c120-vivado-rtl" />

## Who it is for

You can write a state machine and a testbench in VHDL or Verilog, and you want to do it for real on an RFSoC. Perhaps you have used PYNQ overlays and wonder what is inside them. Perhaps your new job has a Vivado project that nobody dares to touch.

Each block that you write yourself comes in VHDL and in Verilog or SystemVerilog, and the page remembers which one you chose. The small finished blocks around it in modules 14 and 15 are in Verilog only. Software runs from PYNQ, with a short bare-metal version where that helps.

## How the course works

**Tcl first.** You may click in the Vivado window to explore. What counts is the script, because only a script can be reviewed, repeated and put into git.

**Simulate, then build, then measure.** The logic of each design has a lab that runs in free simulators in seconds. Most labs hand you a design with a gap or a mistake in it and tests that fail until you have repaired it. The Vivado build comes after that, and the board last.

**Predict first.** Before each build you write down what should come out: the registers, the memories, the clocks. Most bad bitstreams would have been stopped by one number that somebody had written down beforehand.

## Modules

<ModuleList id="c120-vivado-rtl" />

Modules 1 to 5 connect your logic to the processor. Modules 6 to 8 are the plumbing: the bus, DMA and FIFOs, clocks and resets. Modules 9 and 10 set up the converters and their clocks. From module 11 on you use all of it: capture, playback, timing closure and the hand-over to software. The capstone puts it together, and the last module is a catalogue of faults to keep open beside your bench.

**You need:**

- [F7](../f7-building-blocks/index.md), or the same knowledge from work: block RAM, AXI, FIFOs and clocks.
- [101](../c101-first-light/index.md), so that you know the board's connectors and the levels that keep them safe.
- For the simulation labs: the free tools from [S1](../s1-free-sim-tools/index.md). You can do a large part of this course with nothing else.
- For the builds: Vivado from [S2](../s2-vivado-vitis/index.md), with a license that covers RFSoC parts. The free tier does not. [S2, module 4](../s2-vivado-vitis/04-licensing.mdx) lists the ways to get one, including the one for universities.
- For the last step of each module: an RFSoC 4x2 that boots the PYNQ image from [S4](../s4-pynq-bringup/index.md).

:::note[Status]
**In review.** What was checked: the logic of every design is tested in simulation, and each exercise has been seen to fail before it is solved. In modules 1 to 5, the build scripts also run against a small stand-in for Vivado that checks names, connections and addresses. Pins come from Real Digital's constraint files and board settings from its board files. Statements about AMD's tools and blocks come from the AMD documents named at the foot of each page. What was **not** checked: no design here has been built in Vivado yet, and none has run on a board. Pages with such steps say so at the top. Expect to find a property name or an IP version that your Vivado wants differently, and please [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new) when you do. No engineer outside the project has read the course through yet.
:::
