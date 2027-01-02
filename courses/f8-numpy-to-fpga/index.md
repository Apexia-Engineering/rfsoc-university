---
title: "F8 · From NumPy to FPGA"
sidebar_position: 0
description: "Port Python DSP to hardware, prove it bit for bit, parallelize it, and benchmark it honestly."
image: /img/social/f8.png
---

You have DSP that works in NumPy. This course turns it into hardware that gives the same bits, and teaches you how to know that it does. It starts with a three-point smoother and ends with an FM broadcast receiver in RTL, and it uses one real filter on the way from floating point to four samples per clock.

It exists because engineers asked for it. One of them was already porting Python to C on microcontrollers and had run out of speed: how do you parallelize a design, verify it, and benchmark it against the original? That is the table of contents.

<CourseMeta id="f8-numpy-to-fpga" />

## What you can do at the end

- Say whether a piece of NumPy needs an FPGA at all, and how many multipliers it would take.
- Write an integer model that defines the hardware's bits, freeze it, and hold RTL, HLS and C to it.
- Choose word lengths from a worst case and a noise budget, and defend each one.
- Look at eight wrong numbers and tell a math bug from a streaming bug.
- Write a cocotb testbench, and prove that it works by planting bugs for it to find.
- Take one filter from one multiplier to four samples per clock, and read what each version costs.
- Give an honest answer to "how much faster is it?"

## Who it is for

You know Python, and C helps. You need only a little HDL to begin: modules 1 to 3 have none, and module 4 asks you to read a page of it. From module 6 on you write some, in SystemVerilog or VHDL, whichever you prefer. If a clocked block is new to you, take the first modules of [F1](../f1-verilog/index.md) or [F2](../f2-vhdl/index.md) before module 4.

**You need:** the free simulators and the Python environment from [S1](../s1-free-sim-tools/index.md). No board and no license. Module 7 times a C program, so it wants a C compiler. Modules 6, 8 and 9 can count logic with Yosys, which is optional and free.

## Modules

<ModuleList id="f8-numpy-to-fpga" />

**How the labs work.** The files you edit are in `work/`, the reference answers in `solution/`. `make test` checks yours, and `make solution` runs the same tests on the reference. HDL labs take `HDL=sv` (the default) or `HDL=vhdl`. Modules 5 to 7 use the vectors that you freeze in module 2, so take the modules in order.

**Where the exercise in module 4 comes from:** SiliconForgeReserve suggested it on r/FPGA, down to the eight samples. Thank you. The code and the rest of that page were written here, so please send the mistakes to us.

:::note[Status]
**In review.** All nine modules are written. Every lab runs in simulation or on the processor, in both HDLs where the page says so, and every output, count and timing on these pages came from a run. The processor benchmarks come from one machine and yours will differ. **Not checked:** nothing here has been built in Vivado, so every FPGA clock speed is an assumption and says so. The Vitis HLS script in module 8 has not been run. No engineer has worked through the pages yet. If something did not work for you, [tell us what you saw](https://github.com/Apexia-Engineering/rfsoc-university/issues/new?template=lesson-error.yml).
:::
