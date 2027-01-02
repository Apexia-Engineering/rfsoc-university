---
title: "150 · CASPER"
sidebar_position: 0
description: "Simulink yellow blocks and casperfpga, from first compile to 100GbE."
image: /img/social/c150.png
---

Draw a spectrometer, build it, and run it from Python. CASPER is the toolflow that radio astronomers wrote for themselves, and its library of filter banks, FFTs and accumulators is open to everybody. In this course you learn to use it on an RFSoC 4x2, and to judge what comes out.

At the end you can:

- open any CASPER drawing and say what each block becomes in the chip
- set the platform and converter blocks so that you get the clock and the band that you asked for
- choose widths, shift schedules and sync periods, and recognise a wrong one from the spectrum
- control a design with `casperfpga`, read its memories, and prove that what you read is whole and in order
- build the spectrum analyzer that every Tier 1 flow in this university builds, and stream raw samples over 100 Gigabit Ethernet
- find a fault by asking the right questions in the right order

**Who it is for.** You work with radio telescopes, spectrum monitoring or laboratory instruments and your group uses CASPER. Or you want to see how a real, published spectrometer is put together. If you are still choosing a flow, [S5 module 1](../s5-casper-setup/01-version-matrix.mdx) compares them and says what the licenses cost.

<CourseMeta id="c150-casper" />

## Modules

<ModuleList id="c150-casper" />

**You need:** [101](../c101-first-light/index.md), and the setup from [S5](../s5-casper-setup/index.md). To *build* designs: MATLAB with Simulink, Model Composer and Vivado, in versions that fit together. To *use* CASPER's finished designs: Python and an RFSoC 4x2. For the labs of this course: only Python 3 with NumPy. They run on models of the arithmetic and on a simulated board, and the same Python code then talks to the real one. Every exercise and every lab can be done that way, without a board and without a license.

**How to use it.** Modules 1 to 5 explain the parts. Modules 6 to 8 put them together as CASPER's published designs do, 9 is your own design, and 10 is for the day when nothing works. If you have been given a running CASPER board and need results this week, begin with 3, 5 and 10.

**What to take from it:** you can look up what a block does. What takes practice is to see that a smooth and convincing spectrum is wrong: a floor that is better than physics allows, a tone that moves by eight channels, a spectrum made of two halves. Each module has such results to judge. Decide first, and then read on.

:::note[Status]
**In review.** The lessons are written from CASPER's source code, from the settings inside its published models for the RFSoC 4x2, from its documentation and memos, and from AMD's documents. What has been run: all ten labs, integer models of the filter bank, the FFT and the accumulator against NumPy, the real `casperfpga` on a simulated board, and the Python part of CASPER's build on a small design of ours. What has **not** been run: every step in Simulink, Model Composer and Vivado, every step on a board, and the 100 Gb/s link. Those pages say so at the top. No engineer has worked through the course yet. If you do, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
