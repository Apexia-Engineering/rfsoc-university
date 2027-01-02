---
title: "F2 · VHDL"
sidebar_position: 0
description: "VHDL built on Free Range VHDL, with First Steps as the companion on flow and practice."
image: /img/social/f2.png
---

VHDL from the first line to a working serial port, built on two free books: *Free Range VHDL* for the language and *FPGAs with VHDL: First Steps* for the way FPGA engineers actually work.

<CourseMeta id="f2-vhdl" />

## What you will build

Every module with hands-on work ends in a lab that simulates on GHDL, the free simulator from S1. Most are exercises: you write the design, and tests decide whether it works. Along the way you build a blinker, a priority encoder, an 8-bit ALU, a saturating adder, a sequence detector, a ripple-carry adder, a glitch-free PWM, a library of standard circuits and a fixed-point multiplier. You also write a testbench that is graded by the bugs it catches, and a VUnit test suite with random traffic. The capstone is a UART receiver of your own, wired with a FIFO and a transmitter into an echo that builds in Vivado.

Timing puzzles, where you draw waveforms cycle by cycle, check that you can read hardware as well as write it. Every answer is proved by simulating the real VHDL in CI.

## Modules

Take them in order: each builds on the one before.

<ModuleList id="f2-vhdl" />

**How the labs work:** module 2 explains the layout once. In short: edit the files in `rtl/`, run `make test`, and compare with `make solution` when you are done. Labs need the virtual environment from [S1 module 4](../s1-free-sim-tools/04-python-and-cocotb.mdx) to be active.

**How to judge a result:** every module also trains the eye. *Gut checks* show you a waveform, a log or a report, and you decide whether to believe it before you read why. *Left and right limits* say which values are normal, suspicious or impossible. The output in the gut checks is real. `labs/gut-checks` takes the finished designs, makes one mistake in each and runs them, and you can do the same: `make show CASE=latch` prints one case and leaves the broken file in `build/` for you to look at.

**Already know some VHDL?** Do the labs for modules 5, 8, 9 and 13 first. If they are easy, go straight to [module 15](./15-modern-vhdl.mdx) and the capstone.

## Credits

Modules 1 to 14 and 17 adapt *Free Range VHDL* by Bryan Mealy and Fabrizio Tappero (CC BY-SA 3.0) and *FPGAs with VHDL: First Steps* by Helen DeBlumont, used and adapted with her permission. Each page names the chapters it draws on. The examples, labs and exercises are new, and the course updates both books to VHDL-2008, current Vivado and Zynq UltraScale+. Modules 15 and 16 are Apexia additions.

:::note[Status]
**In review.** Every lesson is written. On each change, CI runs every simulation lab, proves every puzzle answer, and checks that most of the gut checks still show what the tools print. The VUnit summary in module 16 and the LUT and flip-flop counts came from real runs that CI does not repeat. Two things are still open: a run of module 17's Vivado build, and a read-through by an engineer. If something did not work for you, [report it](https://github.com/Apexia-Engineering/rfsoc-university/issues/new?template=lesson-error.yml) with the message you saw.
:::
