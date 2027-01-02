---
title: "F4 · DSP for FPGAs"
sidebar_position: 0
description: "Fixed point, filters, multirate, FFTs and super sample rate, bit-true."
image: /img/social/f4.png
---

Signal processing as an FPGA does it: in integers, one clock at a time, with every bit accounted for. You learn how many bits a result needs, what one DSP slice can do, and how filters, oscillators, mixers and FFTs are built from them. Every design has a Python model next to it, and the hardware must match that model to the last bit.

<CourseMeta id="f4-dsp-for-fpgas" />

## What you can do at the end

- Predict a result before you measure it: the SNR of a word length, the floor of an FFT, the spurs of an NCO, the droop of a CIC, the slice count of a filter. Then notice when the real number does not fit.
- Build each of these blocks in VHDL or SystemVerilog and prove it against NumPy.
- Recognize the classic faults from their picture: wrapping, truncation, a path one clock too short, coefficients in the wrong order, a floor that is too good.
- Put the blocks together into a digital down-converter, the front half of every receiver on an RFSoC.

## Who it is for

Engineers who know what a spectrum and a filter are for, and have not yet built one in hardware. If you come from software or MATLAB, this is where the numbers stop being free. If you come from digital design, this is where the signals come in.

**You need:** the free simulators and the Python environment from [S1](../s1-free-sim-tools/index.md), and enough VHDL or Verilog to read a clocked process ([F2](../f2-vhdl/index.md) or [F1](../f1-verilog/index.md)). No board, no license. Two optional steps, in modules 3 and 6, run in Vivado.

## Modules

Take the first two in order. After that you can jump to the block you need, but the capstone uses all of them.

<ModuleList id="f4-dsp-for-fpgas" />

**How the labs work:** each design comes in both languages, in `rtl/`. Edit the one you use and run `make test HDL=vhdl` or `make test HDL=verilog`. `make solution` runs the same tests on the reference answer. The Python models share one small library, `labs/fx.py`, which does fixed-point arithmetic exactly as the hardware does.

:::note[Status]
**In review.** Every number on these pages is derived on the page, computed by a script in the course, or cited. The labs run in simulation on GHDL and Icarus Verilog against their Python models. **Not yet checked:** the builds in Vivado, which are written from AMD's documentation, and an engineer's read-through of the whole course. If something does not match what you see, [tell us](https://github.com/Apexia-Engineering/rfsoc-university/issues/new?template=lesson-error.yml).
:::
