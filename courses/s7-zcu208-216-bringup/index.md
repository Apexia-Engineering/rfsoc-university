---
title: "S7 · ZCU208 and ZCU216 bring-up"
sidebar_position: 0
description: "Assemble, power, clock and test a ZCU208 or ZCU216, and know from its levels whether every channel is healthy."
---

Take a ZCU208 or ZCU216 from its box to a board you can trust. By the end, the cards and cables are fitted safely, you have run AMD's evaluation tool and, on the ZCU208, PYNQ, you know which reference your clocks follow, and a smoke test has compared every ADC channel you can reach.

These boards are the Tier 2 platform: eight or sixteen channels instead of four. The work is different from an RFSoC 4x2 in one way that matters. Here you build the RF path by hand, from bare converter pins, and most of what goes wrong goes wrong there. So this course spends its time on telling a cable fault from a converter fault, a clock fault from a software fault, and a real result from one that only looks good.

<CourseMeta id="s7-zcu208-216-bringup" />

## Modules

<ModuleList id="s7-zcu208-216-bringup" />

**You need:** a ZCU208 or ZCU216 kit, four SMA DC blocks and four female-to-female SMA adapters, and a computer with an Ethernet port. AMD's evaluation tool needs Windows. Read [S4 module 1](../s4-pynq-bringup/01-kit-power-rf-safety.mdx) first for the RF safety rules. On the ZCU208 you will also use S4's modules on flashing and networking.

**No Vivado yet?** The catalog lists S2 first because Tier 2 needs it. Nothing in these six modules runs Vivado, so you can do them in either order.

**No board yet?** All five labs run on a laptop with pretend boards and simulated captures, and every exercise works without hardware. You can learn to read the results before you have any of your own.

**Have a ZCU216?** AMD publishes no PYNQ image for it. Do modules 1 to 3, read 5, and use the evaluation tool route in module 6. Module 4 ends with your options.

:::note[Status]
**In review.** Every module is written against AMD's user guides, data sheets and open-source code for these boards, and the five labs run in CI on simulated data. The steps that need a board or AMD's Windows program **have not yet been run**: those pages say *Board run pending* at the top. No engineer outside the author has read the course through yet. If you run any of it, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
