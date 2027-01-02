---
title: "201 · Multi-tile sync and deterministic latency"
sidebar_position: 0
description: "SYSREF, MTS and repeatable latency across tiles and power cycles."
image: /img/social/c201.png
---

Two converter tiles on one RFSoC share a clock and still disagree about time, by a different amount after every power-up. This course shows you why, how multi-tile sync (MTS) fixes it, and how to prove that it is fixed. Little of this is written down in one place, and the first MTS design you run will usually tell you that it succeeded, whether it did or not.

At the end you can:

- look at a skew between two channels and name its likely cause from its size and from what happens after a restart
- choose a legal SYSREF frequency and capture it in logic without luck
- read the sync driver's log and its return codes, and find the error that it reports as success
- measure skew to a few picoseconds, and say how small a skew your data can show at all
- separate the DACs' skew from the ADCs' when all you have is loopback cables
- run a repeatability test and state the result with its confidence

It is for engineers who can already bring up a board and run Python, and who have never had to make two channels agree. The Python in modules 1, 4 and 5 is enough for anyone. Module 2 has a little VHDL and SystemVerilog.

<CourseMeta id="c201-multi-tile-sync" />

## Modules

<ModuleList id="c201-multi-tile-sync" />

**You need:** for most of the course, only a computer with the [S1 simulation tools](../s1-free-sim-tools/index.md). AMD's own driver code runs there against a model of the tiles, so you can break a sync in every way it can break. Modules 3, 5, 6 and 7 also have steps for a ZCU208 or ZCU216 from [S7](../s7-zcu208-216-bringup/index.md), and for an RFSoC 4x2, whose two ADC tiles are enough for nearly all of it. The board steps need a PYNQ image of release 4.1.0 or newer.

:::note[Status]
**In review.** All seven modules are written against AMD's documents, the source of AMD's converter driver, TI's clock chip data sheet and the open rfsoc_mts design. The eight labs run in open tools, and every result we print comes from them, except where we quote AMD's own logs. Three things are **not done yet**: no step has been run on a board, the constraints and the Tcl script have not been through Vivado, and no engineer has worked through the pages. The model of the tiles uses delays that AMD does not publish and that we chose. It teaches you what each fault looks like, not what your board will measure. If you run a board step, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
