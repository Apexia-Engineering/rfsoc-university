---
title: "S3 · PetaLinux and Yocto host setup"
sidebar_position: 0
description: "A build host for embedded Linux on the RFSoC, from XSA to booting board."
image: /img/social/s3.png
---

Build your own Linux for an RFSoC: a machine that can do it, the hardware description from Vivado, the boot files, a card, and a board that reaches a login prompt. Along the way you learn to read what the tools and the board tell you, so that when one of them goes wrong you know which, and why.

At the end you can choose between AMD's two Linux build systems, set up a host for either, write the device tree lines that no tool can write for you, say from the size of a file whether it will boot, and take any boot log and name the stage where it stopped.

<CourseMeta id="s3-petalinux-yocto" />

## PetaLinux or EDF?

AMD has published its final PetaLinux release and moves new work to the Embedded Development Framework, EDF, which is built on the Yocto Project. This course teaches both, and is clear about which is which: PetaLinux because you will meet it in existing projects, EDF because new ones start there. [Module 1](./01-why-a-vm.mdx) helps you choose.

## Who it is for

Engineers who can use a Linux command line and want their own software on the processors of an RFSoC. If you only want to use the board from Python, the ready-made PYNQ image in [S4](../s4-pynq-bringup/index.md) is enough, and you can come back here when you outgrow it.

## Modules

<ModuleList id="s3-petalinux-yocto" />

**You need:** an Ubuntu machine or virtual machine with 100 GB or more of free disk, 32 GB of memory if you can, and, for your own hardware design, Vivado from [S2](../s2-vivado-vitis/index.md). A ZCU208 or ZCU216 needs no Vivado: AMD's ready images and board packages cover it.

**No board and no AMD tools?** You can still do a good half of it. The labs for the host check, the device tree, the boot files, the serial line and the boot logs run on any Linux machine, and module 7 boots a real kernel on a software model of a Zynq UltraScale+ board.

:::note[Status]
**In review.** All seven modules are written from AMD's, the Yocto Project's and Real Digital's documents and source code. What was run: six labs, including Linux on QEMU's model of a ZCU102, and BOOT.BIN files built with AMD's open source `bootgen`. What was **not** run: Vivado, PetaLinux, a full EDF build, and anything on a board. The seventh lab, the build scripts for the RFSoC 4x2, is therefore untested, and the pages that depend on it say so at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
