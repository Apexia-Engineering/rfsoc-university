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

- `tools` prints the version stamp at the top of the page. **Never type a tool version in a lesson**; it goes stale. If you need a version in prose, change the pin in `toolchains/versions.yaml` and refer to the tool by name. The one exception is a version that is part of a file name, a command or an expected output, such as the PYNQ image `RFSoC4x2-4.1.0.zip` in S4. When that pin changes, search the course for the old version and update it in the same change.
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
  accept={[[0, 2, 1, 3]]}  // optional: other complete orders, when groups cannot say it (groups must not overlap)
/>
```

Keep indentation in `lines`; the page shows it once a line is placed. Lines with identical text, such as two `end if;`, are interchangeable automatically. When any line is longer than 36 characters, the two lists stack vertically so code never wraps.

## Judging results

An experienced engineer knows a wrong number when they see one. A new engineer does not, because nobody told them where the left and right limits are. Every lesson teaches that on purpose, with the parts below. All of them work in any `.mdx` lesson without an import.

### Left and right limits

`<Limits id="f5-tone-sfdr" />` shows a bar of zones from too low to too high, each marked **Normal**, **Check it** or **Wrong**, with what the zone tells you. The learner can type the number they measured. Entries live in `courses/<course>/limits.yaml`:

```yaml
- id: f4-fft-floor-4096
  quantity: FFT noise floor of an ideal 12-bit ADC
  context: 4096-point FFT, full-scale sine, Hann window
  unit: dBFS per bin
  zones:                       # lowest first; each but the last has `upto`
    - {upto: -115, verdict: wrong, says: "Lower than 12 bits can give. Check the FFT scaling, or whether the data is really 12-bit."}
    - {upto: -98, verdict: normal, says: "..."}
    - {upto: -80, verdict: check, says: "..."}
    - {verdict: wrong, says: "..."}
  basis: arithmetic            # physics, arithmetic, datasheet, simulated or rule-of-thumb
  why: One or two sentences on where the limits come from, so the learner can work them out next time.
  source: required when basis is datasheet
  lesson: f4-dsp-for-fpgas/number-formats
```

- **Every limit can be derived or cited.** `basis` says which. Work out the boundaries; do not guess them. Use `rule-of-thumb` only when that is the truth, and say what the rule assumes.
- **`says` names the likely cause and the next check**, not just "too high".
- **Too good is also wrong.** Most limits need a zone on the good side where the result is impossible.
- Give the conditions in `context`. A limit without conditions is a trap.

### Gut checks

`<GutCheck>` shows a result and asks for a call before any explanation: *Believe it*, *Check it first* or *It is wrong*. Then it asks what gave it away.

```mdx
<GutCheck
  id="f4-gut-perfect-adc"
  title="A very good converter"
  call="wrong"
  callWhy={{believe: "...", check: "..."}}
  reasons={["The right reason", {text: "A tempting wrong one", why: "..."}]}
  reason={0}
  tell="What an experienced engineer sees first, and the ten-second check they would run."
>

Any evidence: a code block, a table, a <Plot>, a waveform.

</GutCheck>
```

- Show what a tool really prints. Generate the evidence with the lab or a script; never invent a log that could not happen.
- Mix the calls. About a third should be results you **can** believe that look odd to a beginner. If everything is broken, the learner learns to say "wrong" without looking.

### Field notes, terms and interview questions

- `<FieldNote>...</FieldNote>` goes inline at the end of a sentence: a footnote that opens in place. Use it for the aside a senior engineer would make at your shoulder. State it as engineering reasoning, never as an invented personal story.
- `<Term>SYSREF</Term>` gives a word its plain definition, from `glossary/base.yaml` or the course's `glossary.yaml`. Use it the first time a lesson uses a word a new graduate may not know.
- `<Ask id="f4-ask-rounding" />` shows an interview question from `courses/<course>/questions.yaml`: `id`, `level` (new-grad, engineer, senior), `question`, `answer`, `weak` (what a weak answer leaves out), optional `follow`, `lesson`.

### Plots

`<Plot data={fig} alt="..." caption="..." />` draws JSON made by a script: put `figures/make_figures.py` in the course folder, commit the script and the JSON, and keep each series to 4096 points or fewer. `data` takes `settings`, `x` and `y` (`label`, `min`, `max`, `log`), `series` (`name`, `x` or `x0` and `dx`, `y`, `style`: line, points, stem or step, `dash`), `marks`, `bands`, `lines`, and `heat` for waterfalls and maps. Say in the caption whether the data is simulated or measured.

### Front matter for judgement

```yaml
weight: core               # core = Must know, useful = Good to know, reference = Look it up
matters: One sentence on why this is worth a learner's time.
board_check: pending       # steps on a real board not yet run
tool_check: pending        # steps in Vivado, Vitis, MATLAB or another licensed tool not yet run
engineer_review: pending   # no engineer has worked through the page yet; remove it once one has
rfsoc_book:                # where "Software Defined Radio with Zynq UltraScale+ RFSoC" covers it
  chapters: [9, 12]
  notebooks: [B3]
  note: What the book adds to this page.
```

Be honest with `weight`. `core` means that a first job in this field expects it, or that the rest of the course stands on it. Installers, one tool's menus and labs that combine earlier lessons are `useful` or `reference`. About a third of all lessons are `core`; if everything is must-know, nothing is.

Check a course in a few seconds with `node site/scripts/check-lessons.mjs <course-id> --new`.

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
- *FPGAs with VHDL: First Steps*: adapted with the author's written permission (8 December 2026). Credit it on every page that draws on it, and send adapted pages to the author for comment.
- *Software Defined Radio with Zynq UltraScale+ RFSoC*: free to read, but not ours to copy. Point to chapters and notebooks with `rfsoc_book`; never reuse its text or figures.
- AMD documentation: link to it; write explanations in our own words.

## Figures

- Every signal figure carries its settings strip above it in mono caps: `CF 2.440 GHz · SPAN 80 MHz · RBW 10 kHz`.
- Measured figures state the board, tool versions and sample count.
- Use the brand ramp (dark plum to rose) for spectrograms and waterfalls.
