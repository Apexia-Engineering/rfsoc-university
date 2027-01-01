---
title: "F5 · RF sampling for RFSoC"
sidebar_position: 0
description: "Nyquist zones, converter specs, jitter, spurs and frequency planning: what an RF data converter should give you, and how to tell when it does not."
image: /img/social/f5.png
---

An RFSoC digitizes signals at 3, 4 or 6 GHz without a mixer. That works beautifully when somebody has done the thinking first: which Nyquist zone, which filter, how clean a clock, how much gain, where every spur will land. This course teaches that thinking. By the end you can take a band and a data sheet, predict what a Gen 3 RF data converter will give you, and plan a receiver that survives a design review.

It is also the course where you learn to judge results. Every module asks what a good number looks like, what a suspicious one looks like, and which ones are impossible whatever the plot says. Nothing at room temperature is quieter than −174 dBm in a hertz. A 14-bit converter cannot show 95 dB of SNR over its whole band. SNR does not improve because the frequency went up. A product that grows by 1 dB per dB is not third order. After this course you will see such things at a glance.

<CourseMeta id="f5-rf-sampling" />

## Modules

<ModuleList id="f5-rf-sampling" />

**Who it is for:** engineers and graduates who know what a sine wave, a decibel and a spectrum are, and are new to sampling at RF. You do not need a board, and nothing here needs a license.

**You need:** a browser for the lessons, and Python 3 with NumPy for the eight labs. In three of them you write the functions yourself, and in the last one you write the plan.

**What goes with it:** *Software Defined Radio with Zynq UltraScale+ RFSoC*, free to read, covers the same ground at book length in chapters 8 to 12. Each module points to the chapter and notebook that fit. [Course 101](../c101-first-light/index.md) puts these ideas on a real board.

:::note[Status]
**In review.** All ten modules are written, and the eight labs run in CI. The numbers from AMD come from its public data sheet DS926 and product guide PG269, and every number worked out from them is computed on the page or in a lab. The planner was compared with the University of Strathclyde's open planner. **Not yet done:** nothing here has been measured on a board, and no engineer has worked through the pages from start to finish. If a number looks wrong to you, [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new).
:::
