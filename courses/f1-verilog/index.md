---
title: "F1 · Verilog and SystemVerilog"
sidebar_position: 0
description: "Digital design from zero in Verilog and SystemVerilog, fully simulated."
image: /img/social/f1.png
---

Digital design from zero, in the language most FPGA and chip teams write. You start with one comparator and one register and finish with a serial port that has a FIFO behind it, and at every step you learn to tell a good result from one that only looks good.

<CourseMeta id="f1-verilog" />

## What you can do at the end

- Look at a block of Verilog and say what hardware it describes: which bits are remembered, what logic sits between them, and roughly how many LUTs and flip-flops it costs.
- Write combinational logic without latches, registers without races, and signed arithmetic that matches NumPy bit for bit.
- Read a waveform, a lint report and a synthesis summary, and say which line to worry about first.
- Explain why a design can pass every simulation and still fail on a board, and write code that does not.
- Work with the older Verilog you will meet on the job (`reg`, `wire`, `always @*`) as well as the modern SystemVerilog this course teaches.

## Who it is for

New graduates and working engineers who have not written hardware before, or who wrote some at university and never learned to trust it. You need no FPGA experience. You should be able to read binary and hexadecimal, and follow a short Python function, because Python checks almost everything you build.

**You need:** [S1](../s1-free-sim-tools/index.md) finished, so Icarus Verilog, Verilator, cocotb and the course repository are on your machine. No board and no license.

## Modules

Take them in order. Each one uses the ones before it.

<ModuleList id="f1-verilog" />

## How the labs work

Every lab has the same layout and the same commands.

| Path | What it is |
| --- | --- |
| `rtl/` | The files you edit. Most start unfinished, with `TODO` comments |
| `solution/` | The reference answer. Try the exercise before you open it |
| `tests/` | The tests, in Python with cocotb. They decide whether your design works |

| Command | What it does |
| --- | --- |
| `make test` | Runs the tests on your files. It fails until you finish the exercise |
| `make compile` | Only compiles your files with Icarus, so its error messages are easy to read |
| `make lint` | Asks Verilator what looks wrong |
| `make cost` | Synthesizes your files with Yosys and counts the LUTs, flip-flops and latches |
| `make waves` | Runs the tests and keeps a waveform for GTKWave or Surfer |
| `make solution` | Runs the same tests on the reference answer |

Activate the virtual environment first, from the top of the repository: `source .venv/bin/activate`. `make cost` uses Yosys, an open-source synthesizer. The repository's `requirements.txt` installs it with the other Python packages (S1, module 4). If you set up your environment before Yosys was on that list, add it:

```bash
pip install yowasp-yosys
```

Without it, every lab still works, and the tests that count hardware are skipped. Look for the word `skipped` in the last line of the output. In module 7, for example, the skipped test is the only one that knows whether your buffer became a block RAM.

**Which language first, this or [F2 VHDL](../f2-vhdl/index.md)?** The circuits are the same and so are the habits. Pick the one your team or your target job uses. AMD's own IP and most open-source RFSoC code mix both, so you will end up reading both.

:::note[Status]
**In review.** Every lab runs in simulation in CI, every starter is proved to fail and every reference answer to pass, and every timing puzzle is checked against a real simulator. Resource counts come from Yosys, and the pages say so: nobody has yet built these designs in Vivado or run them on a board, and no engineer has worked through the pages from start to finish. If something did not work for you, [report it](https://github.com/Apexia-Engineering/rfsoc-university/issues/new?template=lesson-error.yml) with the message you saw.
:::
