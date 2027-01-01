---
title: "230 · Wideband datapaths"
sidebar_position: 0
description: "Super sample rate processing, channelizers and full-band 100GbE streaming."
image: /img/social/c230.png
---

An RF-ADC hands you ten billion bytes per second and never waits. This course is about everything that has to keep up with it. You make filters, oscillators and FFTs work on many samples in every clock, split a wide band into channels for the price of one filter, decide what fits into memory and what fits onto a network cable, and send a full band to a server with proof that nothing is missing.

By the end you can look at a requirement such as "record 2 GHz of spectrum" and say within minutes what fits, what does not, and what you would build. And you can tell a healthy spectrum, capture or packet count from a broken one at a glance, because every lesson shows you both.

<CourseMeta id="c230-wideband-datapaths" />

## Modules

<ModuleList id="c230-wideband-datapaths" />

**Who it is for:** engineers who can already write and simulate RTL and know what an FFT and a FIR filter do.

**You need:** [F4](../f4-dsp-for-fpgas/index.md) for the signal processing, and [120](../c120-vivado-rtl/index.md) if you want to put the results on a board. Lessons 1 to 3 and their labs need only the free tools from [S1](../s1-free-sim-tools/02-install-simulators.mdx). Lessons 4 to 6 talk about the ZCU208, the ZCU216 and the RFSoC 4x2, and name the differences, which are larger than you may expect. The designs are in SystemVerilog; F4 has a parallel filter in VHDL as well.

:::note[Status]
**In review.** The five simulation labs and the planner run in CI: the RTL is checked bit for bit against NumPy models, and each test has been seen to fail on a broken design. Board and device numbers were checked against AMD's and Real Digital's documents. What has **not** been done: nothing here has run on a board or over a real 100 Gb/s link, the Vivado script has not been run, and no engineer has worked through the pages yet. Those pages say so at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
