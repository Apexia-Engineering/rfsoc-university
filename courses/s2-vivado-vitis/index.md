---
title: "S2 · Vivado and Vitis: install, licensing, board files"
sidebar_position: 0
description: "Install the AMD tools, license them under the 2026.1 tiers, and add RFSoC board files."
image: /img/social/s2.png
---

Get AMD's tools onto your computer, licensed and talking to your board, and learn what healthy looks like at every step. By the end, Vivado and Vitis build from a script, your board shows up on the cable, and a small design blinks on the RFSoC 4x2. You will also be able to look at an installer, a log, a bitstream or a timing summary and say whether to believe it.

<CourseMeta id="s2-vivado-vitis" />

This is a setup course, so it is short on theory and exact about commands. It is for anyone who will build hardware for an RFSoC. You do not need it for [course 101](../c101-first-light/index.md), which runs on PYNQ's ready-made designs, or for the simulation courses, which use the free tools from [S1](../s1-free-sim-tools/index.md).

## Modules

Take 1 to 4 and then 6 to 8 in order. Module 5 is for you if you have no license. Modules 9 and 10 can wait until you need a second version or a build server. Module 11 tests everything at once.

<ModuleList id="s2-vivado-vitis" />

**You need:** an x86-64 computer with Ubuntu, another Linux from AMD's list, or Windows. Plan on 32 GB of memory and a few hundred gigabytes of free disk for serious work, less to learn on. Module 1 checks your machine before you download anything.

**No paid license?** You are not locked out. Every module has exercises and labs that run without AMD's tools, [module 5](./05-lab-edition.mdx) lists what you can honestly do for free, and the last module builds its design for a small chip that the free tier covers. What you cannot do is make a bitstream for an RFSoC.

:::note[Status]
**In review.** All eleven modules are written against AMD's documentation for the 2026.1 release, AMD's licensing pages, and Real Digital's files for the board, all read in December 2026. The labs were run in open tools: the blinky in two simulators, the scripts against a pretend Vivado, and the log, bitstream and board file readers on real published files. **Nothing here has been run in Vivado or on a board yet**, and no engineer has worked through it. Those pages say so at the top. Prebuilt bitstreams are planned and do not exist yet. If a step behaves differently for you, [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new).
:::
