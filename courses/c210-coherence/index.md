---
title: "210 · Multichannel coherence and calibration"
sidebar_position: 0
description: "Phase, gain and delay alignment across 8 or 16 channels, held over temperature."
image: /img/social/c210.png
---

A ZCU208 has eight RF-ADCs and a ZCU216 has sixteen. To use them as one instrument, for spectrum monitoring with several inputs, for radio astronomy, for MIMO communications or for test equipment, the channels have to agree: in time, in phase and in gain, across the whole band, and still after the board has warmed up. Multi-tile synchronization gets you to within a sample. This course does the rest.

You learn where the differences come from and how large each one is, what the converters do to your phase while you are not looking, how to turn and delay a channel with what the chip already has and with a filter in the fabric, how to measure a channel with a signal you made yourself, and how to tell a good measurement from one that only looks good. At the end you align eight or sixteen simulated channels and hold them within one degree through an hour of warm-up, with code and hardware that you can take to a real board.

<CourseMeta id="c210-coherence" />

## Modules

<ModuleList id="c210-coherence" />

**Who it is for:** engineers who build or use receivers with more than one channel. You should be at home with complex samples and FFTs, and know what MTS does ([course 201](../c201-multi-tile-sync/index.md)). For the filters, [F4](../f4-dsp-for-fpgas/index.md) helps.

**You need:** Python 3 with NumPy, and the free simulators from [S1](../s1-free-sim-tools/index.md). All seven modules and all labs run on a laptop. A ZCU208 or ZCU216 is only needed for the last part of module 7.

**If you have one hour:** read module 1 and the splitter section of module 5. They explain most of the alignment trouble people really have.

**How the numbers are made:** one simulated receiver runs through the whole course. It samples at 4915.2 MSPS, mixes 2000 MHz to zero and decimates by 8, and its channels have errors whose sizes are written in `labs/rx.py`. Wherever a number comes from a data sheet or a paper instead, the page says which.

:::note[Status]
**In review.** All seven modules are written. The nine labs run in simulation: the Python is tested, and the VHDL and SystemVerilog are checked bit for bit against Python models with cocotb on GHDL and Icarus Verilog. Statements about the converters were checked against AMD's PG269 and DS926 and the source of AMD's driver. **Not yet done:** nothing here has run on a board, the HDL has not been through Vivado, and no engineer has worked through the pages yet. Pages with board steps say *Board run pending* at the top. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
