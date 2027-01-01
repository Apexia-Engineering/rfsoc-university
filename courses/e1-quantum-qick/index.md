---
title: "E1 · Quantum control with QICK"
sidebar_position: 0
description: "QICK's firmware and Python API, with pulse sequences on a loopback."
image: /img/social/e1.png
---

A superconducting qubit is driven and read with microwave pulses, and an RFSoC can make and receive all of them without a mixer. QICK is the free firmware and Python library that turns the chip into such a controller. This course teaches it to people who know RF and have never met a qubit.

At the end you can write pulse programs in the current QICK API, calibrate a qubit from nothing on a simulated device, and test a real board with a cable. Most of all, you can judge the results. A T1 that is longer than the sweep, a Rabi curve with too much contrast, a readout that is too clean: you will know why each of these is wrong before you have finished reading the plot.

You need no quantum physics beyond a first course. Each word that a qubit laboratory uses is explained where it first appears.

<CourseMeta id="e1-quantum-qick" />

## Modules

<ModuleList id="e1-quantum-qick" />

**You need:** [course 101](../c101-first-light/index.md) for tones, mixers and I/Q, and Python on a laptop. Modules 1, 2, 4 and 5 need no board at all: you run real QICK programs on a simulated cable and a simulated qubit that we wrote for this course. Modules 3 and 6 have a part for an RFSoC 4x2 or a ZCU216, with **an SD card of its own**, because QICK does not run on the PYNQ release that the other courses use.

:::note[Status]
**In review.** All six modules are written. The seven labs run in CI, and the simulated qubit is tested against the textbook formulas for Rabi, Ramsey, T1 and a driven resonator. The QICK programs were compiled by the real library for the RFSoC 4x2 firmware and played on the simulated board. **Nobody has run the board steps of modules 3 and 6 for this course yet**, the simulated qubit is not a real device, and no engineer or physicist has reviewed the pages. If you try the board steps, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether they worked or not.
:::
