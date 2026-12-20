---
title: "S4 · PYNQ board bring-up"
sidebar_position: 0
description: "Flash, network and run the RFSoC 4x2 with PYNQ, safely."
image: /img/social/s4.png
---

Flash, network and run the RFSoC 4x2 (or the ZCU208) with PYNQ, safely. By the end, your board runs PYNQ 4.0.0, you reach it from your laptop, you have a tested backup, and a smoke test has proved its RF-DACs and RF-ADCs work end to end.

<CourseMeta id="s4-pynq-bringup" />

## Modules

Take them in order. Module 1 comes first for a reason: the RF ports go straight to the converters, and the three rules there are what keep them alive.

<ModuleList id="s4-pynq-bringup" />

**You need:** an RFSoC 4x2 (the Tier 1 board) or a ZCU208, a microSD card reader, a spare branded microSD card of 16 GB or more, and a laptop running Linux, macOS or Windows. No Vivado license: PYNQ images carry prebuilt bitstreams.

**No board yet?** Modules 1, 6 and 7 still teach something useful, and two labs run without one: the backup drill (module 7) and the smoke test's analysis on simulated captures (module 8).

:::note[Status]
**In review.** Every module is written against the PYNQ 4.0.0 image sources and AMD's and Real Digital's documentation, and the two labs run in CI. The steps that need a board **have not yet been run on one**: those pages say *Board run pending* at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
