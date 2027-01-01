---
title: "140 · HLS"
sidebar_position: 0
description: "DSP kernels in C++ with Vitis HLS, dropped between RFDC streams."
image: /img/social/c140.png
---

Write signal processing in C++ and turn it into hardware that takes a sample on every clock. You start with a loop of five lines and work out by hand what a synthesis tool will make of it. Then you learn the few things that decide the speed, the size and the correctness of a kernel. The second half builds the blocks of a receiver, from an oscillator to a channelizer, places them between the streams of the RF data converters, and ends with the spectrum analyzer that every Tier 1 flow in this university builds.

At the end you can:

- predict the initiation interval, the DSP slices and the memories of a kernel before you run a tool, and explain a report that disagrees;
- write fixed-point C++ that matches a NumPy model, or hand-written RTL, to the last bit;
- build a test bench that catches a broken design, and find the faults that C simulation cannot show;
- put a kernel between an <abbr title="RF data converter">RFDC</abbr> stream and a DMA without losing a sample.

<CourseMeta id="c140-hls" />

## Modules

<ModuleList id="c140-hls" />

**You need:** the fixed-point and DSP slice modules of [F4](../f4-dsp-for-fpgas/index.md), C++ at the level of functions, loops and simple templates, and `g++` with the Python environment from [S1](../s1-free-sim-tools/index.md). **You do not need Vitis to learn from this course.** The labs compile with an ordinary C++ compiler, using AMD's open `ap_int` and `ap_fixed` headers, and several of them compare your C++ with RTL in a free simulator. With Vitis from [S2](../s2-vivado-vitis/index.md) you can also synthesize the same kernels. Co-simulation with Vivado's simulator, and a bitstream for the RFSoC 4x2, need a Vivado license. The Vivado side of the last modules builds on [120](../c120-vivado-rtl/index.md).

**Who it is for:** signal-processing and software engineers who want their algorithm in the fabric, and RTL engineers who want to know when C++ is the faster road and when it is not. If you have never written RTL, do module 2 slowly. The people who get good results from HLS are those who can picture the hardware they are asking for.

**What to take from it:** the pragmas are easy to look up. What takes practice is a sense for the numbers: an interval that is too good, a latency that is a question mark, a test that always passes. Every module has results to judge before you read the explanation. Make the call first.

:::note[Status]
**In review.** The lessons are written against AMD's Vitis HLS user guide (UG1399) and AMD's public examples. The C++ of every lab was compiled and run with `g++`, and where a lab compares it with RTL, that ran in Icarus Verilog. Resource counts marked as measured come from the open tool Yosys, not from Vivado. **No kernel has been through Vitis HLS, Vivado or a board for these pages yet**, so the steps that use them are untested, and no engineer has worked through the lessons: each page says so at the top. Reports and log lines from AMD's tools are quoted from AMD's documents and say so. If you run the steps, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
