---
title: "130 · Vitis and embedded Linux"
sidebar_position: 0
description: "Bare metal and Linux on the RFSoC, from the RFdc driver to a networked app."
image: /img/social/c130.png
---

Course 120 ended with a bitstream and a hardware export. This course writes the software for it. At the end you have a spectrum analyzer on an RFSoC 4x2 that starts by itself when you switch it on, sets up its own clocks and converters, and sends spectra over the network, with no screen, no notebook and no laptop attached.

At the end you can:

- read a hardware export and say what a program will find in it, before you write the program;
- exchange data with a DMA engine, an interrupt and a converter tile, and prove that each of them did what you think;
- tell a wrong clock from a lost event, and a stale buffer from a bad signal, by looking at the numbers;
- bring up clocks, converters and your own blocks from C, first without an operating system and then under Linux;
- hand over a board that starts on its own, and a log that says why if it does not.

The way there has two halves. The first six modules run **without an operating system**: one program, one core, and nothing in between. That is where you learn what an address is, why a DMA buffer can be right once and old afterwards, what an interrupt costs, and what the converter driver means when it says "success". The second half moves the same hardware under **Linux**: clock chips, device tree, drivers, network, and the files that start it all.

<CourseMeta id="c130-vitis-linux" />

## Modules

<ModuleList id="c130-vitis-linux" />

## Who it is for

You write C, or you read it and can change it, and you have built a design in Vivado or can use one that somebody else built. You do not need experience with microcontrollers or with Linux drivers. If you come from FPGA design, modules 2 to 5 show what your registers look like from the other side. If you come from software, they show why this processor is not a small laptop.

**You need:**

- The designs of [course 120](../c120-vivado-rtl/index.md), or its exported `.xsa` and `.bit` files.
- Vitis from [S2](../s2-vivado-vitis/index.md), and PetaLinux from [S3](../s3-petalinux-yocto/index.md) for the second half.
- An RFSoC 4x2 for the steps that run on the board. Most labs also run on your computer. Modules 2 to 6 compile AMD's own driver sources there and run them against models of the hardware, so you can make every mistake of this course without a board.

:::note[Status]
**In review.** The labs that are marked for simulation run in CI, and the output printed in modules 1 to 6 comes from them or from AMD's own source code, unless the page calls it an example. The output printed in modules 7 to 13 comes from three places: from the labs, from a real Linux kernel that ran on an emulated board without a PL ([how those captures were made](https://github.com/Apexia-Engineering/rfsoc-university/blob/main/courses/c130-vitis-linux/labs/uio/qemu/README.txt)), or from us, and then the page calls it an example. Registers, clocks and function calls were checked against AMD's documents, the driver source and Real Digital's design for the board. What has **not** been done yet: nobody has built these programs with Vitis or PetaLinux, run them on a board, or read the pages through as an independent engineer. Those pages say so at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
