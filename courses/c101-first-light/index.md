---
title: "101 · First light"
sidebar_position: 0
image: /img/social/c101.png
description: "Board tour, RF safety, Gen 3 converters and a first capture and transmit."
---

The first true RFSoC course. You map the RFSoC 4x2 port by port, learn the levels that keep its converters safe, see what is inside a Gen 3 RF-ADC and RF-DAC, and then capture and transmit your own signals and measure them properly. Everything runs on the PYNQ image from S4: no Vivado, no license.

<CourseMeta id="c101-first-light" />

## Modules

<ModuleList id="c101-first-light" />

**You need:** an RFSoC 4x2 that has passed the [S4 smoke test](../s4-pynq-bringup/08-smoke-test.mdx), with its two loopback cables. A signal generator and fixed SMA attenuators help in the later modules but are not required.

:::note[Status]
**In review.** All nine modules are written against the PYNQ 4.0.0 sources and AMD's and Real Digital's documentation, and the five labs run in CI. The steps that need a board **have not yet been run on one**: those pages say *Board run pending* at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
