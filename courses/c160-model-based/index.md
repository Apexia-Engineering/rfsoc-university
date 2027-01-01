---
title: "160 · Model-based design"
sidebar_position: 0
description: "HDL Coder, SoC Blockset, Vitis Model Composer and Apexia Fabric."
image: /img/social/c160.png
---

Let a model write the hardware, and know enough to check its work. You size fixed-point types so that no input can break them, wrap generated filters in AXI4-Stream, open a real generated design of 165,000 lines, and build the spectrum analyzer of Tier 1 with a signal chain that comes from MATLAB.

The course is for engineers who think in signals and need hardware, and for FPGA engineers who have to live with what such tools produce. It is as much about judging generated hardware as about generating it: what the types cost, why a simulation is a thousand times slower than the chip, and which two green reports can still be wrong together.

<CourseMeta id="c160-model-based" />

## Modules

Take 1, 2, 6 and 7 in order. They are the core. Modules 3, 4 and 5 each look at one more tool, and you can read them when you need them.

<ModuleList id="c160-model-based" />

**You need:** [S6](../s6-matlab-setup/index.md), and the free tools from [S1](../s1-free-sim-tools/index.md). MATLAB with HDL Coder and DSP HDL Toolbox for the sections that generate HDL. An RFSoC 4x2 for the last step of module 6.

**No MATLAB?** You can still do most of it. Every design idea has a counterpart in Python or HDL that runs with free tools, and the tests are the same: fixed-point sizing, DSP counts, the AXI4-Stream shell in VHDL or SystemVerilog, a real HDL Coder FFT to open and simulate, the clock enable that hides a timing failure, and the capstone with a stand-in for the generated chain. What you miss is pressing the button.

**Which board?** The RFSoC 4x2 is **not** supported by MathWorks' SoC Blockset, which builds for the ZCU111, ZCU208, ZCU216 and ZCU670. The course uses the route that works on every board: generate an IP core or plain HDL, and place it in your own Vivado design.

:::note[Status]
**In review.** All seven modules are written, and the nine labs run in CI with free tools. The large generated design is fetched by hand and not in CI. **We have no MATLAB, Vivado or Model Composer license**: the MATLAB code and the steps in those tools follow the vendors' documentation and have not been run, and the capstone has not been on a board. Those pages say so at the top. Apexia publishes this course and makes one of the tools in it, Fabric, in module 5. No engineer has worked through the course yet. If you do, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
