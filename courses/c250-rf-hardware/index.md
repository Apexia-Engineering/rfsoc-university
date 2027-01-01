---
title: "250 · RF hardware around the RFSoC"
sidebar_position: 0
description: "Front ends, baluns, clock hardware, custom carriers, thermal design, shielding and test fixtures, for engineers who know digital."
image: /img/social/c250.png
---

An RFSoC puts converters, logic and processors in one chip. Everything around it is still analog: the parts that protect the input, the balun, the clock, the copper, the cooling and the box. This course is for people who are at home in the FPGA and get nervous when the signal leaves it.

By the end you can design a front end that survives a 1 W accident, trace a poor second harmonic to the balun or the converter, find the part that sets your clock's jitter, review a carrier board before it is built, budget the die temperature in a closed box, and take a test fixture out of a measurement. In each module you learn what a result should look like, and which results cannot be true.

<CourseMeta id="c250-rf-hardware" />

## Modules

<ModuleList id="c250-rf-hardware" />

**You need:** sampling, noise and jitter from [F5](../f5-rf-sampling/index.md), and Python 3 with NumPy and SciPy. No board, no RF instruments and no licensed tool. If you have a board or an analyzer, several modules say what to try on it.

**The labs** are nine small Python projects. In six of them you complete the functions and the tests check your answer. They read and judge S-parameter files, walk an overload through a receiver, turn balun balance into harmonics, add up a clock chain, size capacitors and supply orders, solve for die temperature, and de-embed a fixture. The other three are tools to read, run and change: a trace calculator with a field solver beside it, and a model of a shielded box.

:::note[Status]
**In review.** All six modules are written from AMD's documents and from the data sheets named on each page, and every lab runs in CI. The labs are tested against published values where there are any: TI's printed jitter figures, AMD's loop filter bandwidth, textbook tables for trace impedance, AMD's own stack-up, and a published shielding model. All S-parameter files are synthetic. **Nothing here has been measured on hardware**, and no RF engineer has worked through the course yet. If you find an error, [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new).
:::
