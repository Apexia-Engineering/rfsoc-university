---
title: "S5 · CASPER toolflow setup"
sidebar_position: 0
description: "The tested CASPER stack for the RFSoC 4x2, in a VM or container."
image: /img/social/s5.png
---

CASPER is how radio astronomers build spectrometers: you draw the signal chain, type one command, and read the registers from Python. It is also the hardest toolchain in this course to install, because five programs from three organisations must agree on their versions. This setup course gets you there in order, and tells you at each step how to know that it worked.

At the end you can:

- say whether CASPER is the right flow for you, and what its licenses cost, before you spend anything
- choose a set of versions that CASPER, AMD and MathWorks all agree on, and keep it in a virtual machine or a container
- find a wrong line in the settings in one second instead of after an hour's build
- connect to a board with `casperfpga`, and tell a healthy register from a dead one and from a byte-swapped one
- build, inspect, load and test a first design on the RFSoC 4x2

**Who it is for.** You are joining a group that uses CASPER, or you want to take [course 150](../c150-casper/index.md). If you are still choosing a flow, read [module 1](./01-version-matrix.mdx) and then decide. It makes the case against as well as the case for.

<CourseMeta id="s5-casper-setup" />

## Modules

<ModuleList id="s5-casper-setup" />

**You need:** to *build* designs, a 64-bit Intel or AMD computer with 32 GB of memory and 500 GB of free disk, and licenses for MATLAB with Simulink, Vivado and Model Composer. To *use* finished designs, only Python and an RFSoC 4x2. For module 6 and most of the exercises, only Python: a simulated board stands in for the real one.

:::note[Status]
**In review.** All nine modules are written from CASPER's documentation and source code and from AMD's and MathWorks' support lists, read in December 2026. What has been run: the five labs, the real `casperfpga` on a simulated board, CASPER's start script, and the Python part of its build for the RFSoC 4x2, on three branches, with stand-ins for the licensed programs. What has **not** been run: anything that needs MATLAB, Model Composer, Vivado, Vitis, a container with those tools, or a board. Those pages say so at the top. No engineer has worked through the course yet. If you do, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
