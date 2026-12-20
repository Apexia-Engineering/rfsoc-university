# Style guide

How RFSoC University lessons and labs are written. The goal: a learner can follow any page without guessing, and every number on it is true for the pinned tools.

## Voice

- **Lead with the result.** The first sentence of a lesson says what the learner will have when it ends.
- **Name the platform, not the category:** "the RFSoC 4x2 in Vivado 2026.1", not "modern FPGA boards".
- **Quantify or drop it.** Sample rates, bandwidths, clock frequencies and resource counts carry units.
- **Say the caveat with the claim:** "runs fully in simulation", "needs a licensed Vivado; a prebuilt bitstream is provided".
- **Plain words, short sentences.** One action per numbered step. No emoji. No em dashes.
- **Team voice.** No staff names in lessons. Apexia appears as the publisher, not the hero.

## Lesson files

- One lesson per file: `NN-short-name.md` (or `.mdx` when it imports components or code).
- Front matter, always:

  ```yaml
  ---
  title: "Smoke test: a counter in VHDL and Verilog"
  sidebar_position: 8
  description: One sentence for search results and link previews.
  tools: [ghdl, iverilog, cocotb]   # keys from toolchains/versions.yaml
  ---
  ```

- `tools` prints the version stamp at the top of the page. **Never type a tool version in a lesson**; it goes stale. If you need a version in prose, change the pin in `toolchains/versions.yaml` and refer to the tool by name. The one exception is a version that is part of a file name, a command or an expected output, such as the PYNQ image `RFSoC4x2-4.0.0.zip` in S4. When that pin changes, search the course for the old version and update it in the same change.
- `board_check: pending` marks a lesson whose steps on real hardware have not been run yet. The stamp then reads *Written for* instead of *Tested with* and adds *Board run pending*. Remove the line once someone has run every board step on the page and fixed what they found.
- Section order for a lesson: what you will build, steps, check your work, if it does not work.
- Show code from the lab with a raw import, so the page and the lab can never disagree:

  ```mdx
  import CodeBlock from '@theme/CodeBlock';
  import src from '!!raw-loader!./labs/smoke-test/rtl/counter.vhd';

  <CodeBlock language="vhdl" title="rtl/counter.vhd">{src}</CodeBlock>
  ```

- Where a design exists in both HDLs, show it in tabs with `groupId="hdl"` so the learner's choice sticks across pages.
- Error tables have three columns: the exact message, the cause, the fix.

## Exercises

Every lesson should make the learner do something, not just read. Four components are available in any `.mdx` lesson without an import. Each one checks the answer in the browser, explains mistakes, and remembers what the learner solved (in their browser only).

| Component | Use it for |
| --- | --- |
| `<Quiz>` | Concepts and misconceptions: one or more multiple-choice questions |
| `<NumericAnswer>` | Calculations: aliasing, timing budgets, bit growth, clock ratios |
| `<WaveDraw>` | Timing: the learner draws waveforms cycle by cycle |
| `<Parsons>` | Code structure: put shuffled lines in order, leave out the distractors |

Rules for all of them:

- **ids are permanent.** Use `<course>-<slug>`, for example `f2-latch`. Progress is stored against the id, so never rename one after it is published, and never reuse one.
- **One idea per exercise.** If a question tests two things, split it.
- **Every wrong answer teaches.** Give each wrong choice a `why`, and give `NumericAnswer` a `trap` for every common mistake you can predict. Generic "try again" is the fallback, not the plan.
- **Explain the right answer too.** `explain` shows once the learner gets it, or asks to see it after two tries.
- **Put the exercise right after the idea it tests**, not in a block at the end.

### Quiz

```mdx
<Quiz
  id="f7-axis-rules"
  title="Who may wait for whom"
  questions={[
    {
      prompt: "Which of these is the sink allowed to do?",
      choices: ["Hold `TREADY` low until it sees `TVALID`", {text: "Change `TDATA`", why: "A sink never drives `TDATA`."}],
      answer: 0,          // an array, like [0, 2], makes it choose-all-that-apply
      explain: "The rules constrain the source...",
    },
  ]}
/>
```

A choice string with line breaks renders as code. Backticks in any string render as inline code.

### NumericAnswer

```mdx
<NumericAnswer
  id="f5-alias-zone2"
  prompt="A 3.5 GHz tone reaches the same ADC. At what frequency does it appear?"
  answer={1.4152}
  tolerance={0.0005}        // absolute, in the answer's unit; default 0.1 %
  unit="GHz"
  traps={[{value: 1.0424, why: "That is the distance from Nyquist. Fold around fs instead."}]}
  hint="Shown after a wrong answer that matches no trap."
  explain="4.9152 - 3.5 = 1.4152 GHz."
/>
```

### WaveDraw

A timing puzzle lives in its own `exercises/<name>.wave.json` next to the lesson, and the lesson imports it:

```mdx
import dffPuzzle from './exercises/dff-enable.wave.json';

<WaveDraw puzzle={dffPuzzle} />
```

```json
{
  "id": "f2-dff-enable",
  "title": "Draw q for a flip-flop with enable",
  "prompt": "Reset is high in cycle 0. Draw `q` from cycle 1 on.",
  "cycles": 12,
  "signals": [
    {"name": "clk", "clock": true},
    {"name": "rst", "given": [1,0,0,0,0,0,0,0,0,0,1,0]},
    {"name": "q",   "answer": [null,0,0,1,0,0,0,0,1,1,1,0]}
  ],
  "hints": ["First hint, after one wrong check", "Second hint"],
  "explain": "Shown when solved.",
  "verify": {"sources": ["rtl/dff_en.vhd"], "top": "dff_en", "clock": "clk", "inputs": ["rst", "en", "d"], "outputs": ["q"]}
}
```

- A lane is `given` (shown), `answer` (drawn and graded) or `draw` (drawn and graded by `rules`). Add `"bus": true` with `width` for multi-bit values, or `values` for a symbolic palette such as `["A", "B", "C"]`.
- `null` in an answer means unknown and not graded. The page hatches and locks those cells.
- **The timing convention is fixed for the whole course:** cycle k runs from rising edge k to rising edge k+1. Inputs change just after the edge that starts their cycle. A register shows its new value one cycle after the inputs that caused it. Cycle 0 has no edge before it, so start every puzzle with reset high in cycle 0 and leave registered outputs `null` there.
- **Every answer-graded puzzle needs a `verify` block** pointing at real HDL in `exercises/rtl/` (or at a lab's `rtl/`). `make waves` writes a testbench from the puzzle, runs it on GHDL for VHDL sources and Icarus for Verilog sources, and fails if any graded cell differs. CI runs it on every push, so a puzzle can never teach timing the simulators disagree with.
- Rule-graded puzzles (`"rules": {"type": "axis-source", ...}`) accept any correct drawing. They need an `example`, which `make waves` grades with the page's own model.

### Parsons

```mdx
<Parsons
  id="f2-dff-order"
  prompt="Put the lines of the process in order. Two lines do not belong."
  lines={["process (clk)", "begin", "  if rising_edge(clk) then", "..."]}
  distractors={[{text: "  if clk = '1' then", why: "That tests the level, not the edge: a latch."}]}
  swappable={[[3, 4]]}   // optional: solution lines that may come in either order
/>
```

Keep indentation in `lines`; the page shows it once a line is placed. Lines with identical text, such as two `end if;`, are interchangeable automatically. When any line is longer than 36 characters, the two lists stack vertically so code never wraps.

## Labs

- Each lab lives in `courses/<course>/labs/<lab>/` with:
  - `lab.yaml`: `title`, `course`, `tools`, and `ci` (`sim`, `vivado` or `board`).
  - a `Makefile` whose `test` target exits non-zero on any failure;
  - `rtl/`, `tb/`, `tests/`, `constraints/`, `scripts/` as needed.
- `ci: sim` labs run on every push in the sim container. `ci: vivado` labs build on the licensed runner and publish their bitstreams as release assets. `ci: board` labs run by hand on real hardware before a release.
- Build Vivado projects from Tcl (`scripts/build.tcl`), never from committed `.xpr` files.
- Every lab has a test that has been seen to fail: break the design on purpose once and confirm the test catches it.
- Put an SPDX header at the top of every source file:

  ```vhdl
  -- SPDX-FileCopyrightText: 2026 Apexia LLC
  -- SPDX-License-Identifier: MIT
  ```

## Source texts

- *Free Range VHDL* (CC BY-SA 3.0): adapt freely. Any page that adapts it carries an attribution line at its foot and stays CC BY-SA.
- *FPGAs with VHDL: First Steps*: link and assign chapters only, until written permission to adapt is received.
- AMD documentation: link to it; write explanations in our own words.

## Figures

- Every signal figure carries its settings strip above it in mono caps: `CF 2.440 GHz · SPAN 80 MHz · RBW 10 kHz`.
- Measured figures state the board, tool versions and sample count.
- Use the brand ramp (dark plum to rose) for spectrograms and waterfalls.
