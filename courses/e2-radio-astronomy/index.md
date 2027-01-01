---
title: "E2 · Radio astronomy instruments"
sidebar_position: 0
description: "Spectrometers, correlators, beamformers and RFI, on CASPER."
image: /img/social/e2.png
---

Radio astronomy measures noise inside much stronger noise, and it has done so for decades with the same three instruments: the spectrometer, the correlator and the beamformer. They teach anyone who builds wideband receivers, because every shortcut shows up in the result. In this elective you learn what each of them measures and how well, build the important parts yourself, and learn to tell a signal from the sky from one that your own board makes.

At the end you can work out the weakest signal an instrument can see, recover a spectral line far below the noise, correlate two inputs and turn the phase into a cable length in picoseconds, and remove interference without bending the answer.

<CourseMeta id="e2-radio-astronomy" />

## Modules

<ModuleList id="e2-radio-astronomy" />

**Who it is for:** engineers and students who have finished [101](../c101-first-light/index.md). [150](../c150-casper/index.md) helps with the CASPER parts and is not required for the labs. Astronomy is explained as it comes up.

**You need:** Python 3 with NumPy for modules 1 to 4, and GHDL or Icarus Verilog with cocotb for the X-engine in module 5. The bench part of module 5 uses an RFSoC 4x2, a noise source or the board's own DAC, a splitter, a low-pass filter, an attenuator and cables of two lengths. Everything also runs on a simulated bench.

:::note[Status]
**In review.** All five modules are written. The six labs run in simulation: the Python on simulated skies and benches, the X-engine in VHDL and SystemVerilog against a NumPy model. Formulas were derived on the pages and checked with those labs, and facts about telescopes and CASPER's designs come from the documents named at the foot of each page. **Nothing has been run on a board yet.** The steps of module 5 on an RFSoC 4x2 and the CASPER spectrometer in module 2 are marked, and no engineer has read the course through yet. If you run them, [tell us what happened](https://github.com/Apexia-Engineering/rfsoc-university/issues/new), whether it worked or not.
:::
