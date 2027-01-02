---
title: "F3 · Verification"
sidebar_position: 0
description: "Self-checking tests, cocotb, coverage, a first proof, and CI for hardware. Graded by planted bugs."
image: /img/social/f3.png
---

A test that passes tells you one of two things: the design is right, or the test would have passed anyway. This course is about telling them apart.

<CourseMeta id="f3-verification" />

## What you can do at the end

- Build a testbench with a driver, monitors, a model and a scoreboard, in cocotb or in VHDL.
- Write a Python model that matches the hardware bit for bit, and explain every difference of one step.
- Work out the chance that a random test has met a corner case, and change the odds.
- Write assertions, and let a free solver prove a handshake or find the one input in 2⁶⁴ that breaks an adder.
- Run everything on every push, and say how many clean seeds it takes to call a bug fixed.
- Put a number on a test, by counting how many planted bugs it catches.

## How it works

In the other courses the tests are given and you write the design. Here it is the other way round. The design is given and correct, and **you write the test**. Then the lab breaks the design in six to eight ways, one at a time, and counts how often your test notices:

```text
  drops_last         caught  simple: packet 0: total 3, expected 6 (difference -3)
  keeps_old_sum      MISSED
  unsigned_samples   MISSED
```

Every lab starts with a test that passes and catches almost nothing. You are done when nothing is MISSED.

## Who it is for, and what you need

It is for new engineers who can read a clocked process and have written a first testbench, and for experienced ones who want to know what their tests are worth. If you come from software, the Python will be easy and module 3 will be new.

- [S1](../s1-free-sim-tools/index.md) finished, with the virtual environment active. No board, no license.
- Enough Verilog ([F1](../f1-verilog/index.md)) or VHDL ([F2](../f2-vhdl/index.md)) to read a short design. Most designs come in both, and the tests do not care which one you use.
- Basic Python, and NumPy for modules 2 and 8.
- For module 6, two more packages: `pip install yowasp-yosys z3-solver`.

## Modules

<ModuleList id="f3-verification" />

**In a hurry?** Modules 1, 2 and 3 are the base. Then take module 4, and go to the capstone. Module 5 is for VHDL teams. Module 6 stands on its own, apart from the design it borrows from module 3.

In every lab: `make test` runs your test on the good design, `make grade` adds the planted bugs, and `make solution` shows what the reference test catches. Add `HDL=vhdl` for the VHDL version where there is one.

:::note[Status]
**In review.** All eight modules are written. Every lab has been run: the designs on Icarus Verilog and GHDL, the line coverage and the race on Verilator, the proofs with SymbiYosys and z3, and every planted bug is caught by the reference tests, while the starters miss most of them. All output on the pages comes from those runs. The GitHub Actions file passes a syntax checker and its test commands were run by hand, but **it has not yet run on GitHub**. No engineer has worked through the course from start to finish yet. If something did not work for you, [report it](https://github.com/Apexia-Engineering/rfsoc-university/issues/new?template=lesson-error.yml) with the message you saw.
:::
