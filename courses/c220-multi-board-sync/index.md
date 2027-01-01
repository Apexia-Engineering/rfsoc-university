---
title: "220 · Multi-board synchronization"
sidebar_position: 0
description: "Several boards sampling coherently as one array."
image: /img/social/c220.png
---

One RFSoC board gives you eight or sixteen channels. When you need more, or when your antennas are far apart, you need several boards that behave as one. This course teaches what the boards must share, how to share it over cables, GPS or fibre, and above all how to tell whether it worked.

At the end you can design the timing for an array of boards, predict in how many ways a clock plan can start up, build the trigger and timestamp circuits in VHDL or SystemVerilog, and read a phase record well enough to say "not locked", "warming up" or "a divider slipped" at a glance. You will have added two boards together in simulation and measured the 3 dB that the second one is for.

It is for engineers who have one board working and aligned. The examples come from radio astronomy, spectrum monitoring over a city, and communications test.

<CourseMeta id="c220-multi-board-sync" />

## Modules

<ModuleList id="c220-multi-board-sync" />

**You need:** [course 210](../c210-coherence/index.md), or an understanding of MTS and of phase calibration on one board. Every lab runs on a laptop with Python and the free simulators from [S1](../s1-free-sim-tools/index.md). The last part of module 5 uses two real boards of the same type, a 10 MHz source with two outputs, and two equal cables.

:::note[Status]
**In review.** All five modules are written. The six labs run in CI: the HDL in both Icarus Verilog and GHDL, the Allan deviation code against NIST's published test data, and the clock plan checker against TI's worked examples. Statements about chips and boards were checked against the documents named at the foot of each page. **Nobody has run the two-board procedure on hardware yet**, no design was built in Vivado, and no engineer has reviewed the pages. If you try the board steps, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether they worked or not.
:::
