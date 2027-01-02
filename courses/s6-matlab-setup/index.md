---
title: "S6 · MATLAB, Simulink and Vitis Model Composer setup"
sidebar_position: 0
description: "The MathWorks and AMD model-based tools, in versions that work together."
image: /img/social/s6.png
---

Set up the tools that turn a model into hardware: HDL Coder, DSP HDL Toolbox, SoC Blockset and Vitis Model Composer. By the end you know which of them you can have, which versions go together, and you have taken one small filter from a formula to Verilog with every bit accounted for.

This course is for engineers and students who want to do course [160](../c160-model-based/index.md), and for anyone who has to decide whether a model-based flow is worth its price. It says plainly what the tools do not do. The course's own board, the RFSoC 4x2, is not supported by SoC Blockset, and module 4 shows the way around that.

<CourseMeta id="s6-matlab-setup" />

## Modules

Modules 1 and 2 cost nothing and come before any download. After them, take only what your path needs: module 3 for AMD's blocks, module 4 for SoC Blockset, and module 5 for everybody.

<ModuleList id="s6-matlab-setup" />

**You need:** the free tools from [S1](../s1-free-sim-tools/index.md). MATLAB with HDL Coder, and the course's Vivado from [S2](../s2-vivado-vitis/index.md), for the parts that use them.

**No MATLAB?** Do modules 1 and 2 to know what you are missing, skip 3, read the first half of 4, and do all of 5 except one section. The Python model, the Verilog and the comparison run with free tools.

:::note[Status]
**In review.** All five modules are written from MathWorks' and AMD's documentation, read in December 2026, and both labs run in CI with the free tools. **We have no MATLAB, Vivado or Model Composer license**, so the steps in those tools and the MATLAB files have not been run: those pages say so at the top. No engineer has worked through the course yet. If you do, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
