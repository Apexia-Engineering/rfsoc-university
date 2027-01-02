---
title: "110 · PYNQ"
sidebar_position: 0
description: "Overlays, DMA and the RF data converters from Python, through to your own overlay."
image: /img/social/c110.png
---

Control an RFSoC from Python, and know what happens underneath. You start with single registers, move on to interrupts, buffers and DMA, open the files an overlay is made of and write drivers for them. Then you set up the RF data converters and their clocks, build a capture path of your own, and finish with the spectrum analyzer that every Tier 1 flow in this university builds.

<CourseMeta id="c110-pynq" />

## Modules

<ModuleList id="c110-pynq" />

**You need:** [101](../c101-first-light/index.md), Python at the level of functions and classes, and a laptop. Modules 1 to 6 can be done almost entirely without a board: their labs run on a model of the hardware that follows AMD's register descriptions, and you run the same driver files on the board afterwards. For the board parts you need an RFSoC 4x2 that has passed the [S4 smoke test](../s4-pynq-bringup/08-smoke-test.mdx). Building your own overlay needs Vivado with a license that covers the RFSoC ([S2](../s2-vivado-vitis/index.md)).

**Who it is for:** engineers who want results from the board soon, and software people who have been handed a bitstream. If you would rather begin with the hardware design, [120](../c120-vivado-rtl/index.md) builds the same path from a blank project.

**What to take from it:** the commands are easy to look up. What takes practice is judging what comes back: a register that agrees with you and does nothing, a DMA that says it is done and is not, a buffer that is half old. Every module has results to judge before you read the explanation. Make the call first.

:::note[Status]
**In review.** The lessons are written against the source of the PYNQ release that this university uses, the source of its base overlay, and AMD's product guides. The labs run in CI on fake hardware, and PYNQ's own DMA, GPIO, interrupt and overlay classes were run against the same fake blocks to check them. The steps that need a board or Vivado **have not been run yet**, and no engineer has worked through the pages: each page says so at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
