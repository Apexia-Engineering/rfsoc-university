# Explorers

An explorer lets a learner move the numbers and see what happens: a picture, the numbers themselves, and one line that says whether the current state **Looks right**, is **Suspicious** or is **Wrong**, and why. Use one where a lesson explains a trade-off that a formula alone does not make you feel.

All of them work in any `.mdx` lesson without an import, and with no props:

```mdx
<AliasExplorer />
```

Each one starts in a sensible state, has a row of situations to try (one or more of them wrong on purpose), and ends with a fold-out that gives the formulas and what the model leaves out. They run in the browser, work with the keyboard and on a phone, and need no board.

## Props

Every explorer takes one optional prop, `start`, which changes some of its starting values. The rest keep their defaults.

```mdx
<AliasExplorer start={{tone: 3500, nco: 1228.8}} />
```

Values outside a slider's range are drawn, but the slider stops at its end, so stay inside it.

| Name | What it teaches | `start` keys |
| --- | --- | --- |
| `AliasExplorer` | Where a tone and its harmonics land after folding, the NCO and the decimator; why fs/4 and zone edges are bad places for a test tone | `fs` (MSPS), `tone` (MHz), `nco` (MHz, added to every line), `decim` |
| `WindowExplorer` | Leakage, scalloping and when two tones look like one, for three windows | `win` (`'rect'`, `'hann'`, `'bh4'`), `offset` (bins), `spacing` (bins), `level2` (dBFS) |
| `QuantizeExplorer` | SNR against 6.02N + 1.76, where the noise goes, and what floor, round and toward zero each do | `bits`, `level` (dBFS), `rounding` (`'nearest'`, `'floor'`, `'zero'`) |
| `FirExplorer` | Taps set the transition, coefficient bits set the stop band, and one cannot buy the other | `taps`, `cutoff` (fraction of fs), `bits` |
| `CicExplorer` | Droop, alias rejection at the band edge, and word growth | `r`, `n`, `m` (1 or 2), `band` (fraction of the output rate) |
| `JitterExplorer` | Whether the clock or the converter sets the SNR, and which measured SNR is impossible | `jitter` (fs rms), `fin` (MHz), `enob` |
| `GainChainExplorer` | Cascade noise figure and IIP3, level at the ADC in dBm and dBFS, and the range between too little and too much gain | `stages` (1 to 5 of `{name, gain, nf, iip3}`), `input` (dBm), `bw` (MHz), `adcNsd` (dBFS/Hz) |
| `SlackExplorer` | What fills a clock period, setup slack and Fmax, and whether logic or routing is to blame | `period`, `tcq`, `lut`, `net`, `setup`, `skew`, `uncertainty` (ns), `levels` |
| `MtbfExplorer` | How steeply the time between synchronizer failures depends on settling time and stages | `fclk` (MHz), `fdata` (million changes per second), `tau` (ps), `t0` (ps), `stages`, `lost` (ns) |
| `FifoExplorer` | How deep a FIFO must be for a burst, and why depth does not fix a rate mismatch | `write`, `read` (Msamples/s), `burst`, `gap`, `depth` (samples; depth is a power of two) |
| `AxisExplorer` | When a word moves on AXI4-Stream, clock by clock, and what a broken source looks like | `pattern` (eight 0 or 1 values for ready), `mode` (`'steady'`, `'gaps'`, `'free'`, `'drops'`) |
| `ThroughputExplorer` | Bits per second against an AXI stream, one PS port, DDR4 and 100G Ethernet | `rate` (MSPS), `bits`, `iq`, `decim`, `channels`, `clock` (MHz), `width` (bits), `path` (`'stream'`, `'pl'`, `'ps'`, `'eth'`) |
| `ChannelizerExplorer` | Overlap and leakage of a polyphase filter bank against a plain FFT, and why one tone can show in two channels | `channels`, `taps` (per channel), `tone` (channels from the centre), `rate` (MSPS) |
| `FloorExplorer` | Where the FFT noise floor belongs, how far single bins scatter, and what a wrong floor tells you | `n`, `averages`, `bits` (effective), `rate` (MSPS) |

`JitterExplorer` and `FloorExplorer` also have a button that lets learners type a number they measured and have it judged.

## Using one in a lesson

- **Ask first.** Put a question before the explorer: "Where will a 3.5 GHz tone show up? Decide, then check." Moving sliders without a question teaches little.
- **Say what to do with it.** One or two numbered steps, such as "Set the taps to 200 and leave the coefficients at 8 bits. What did you gain?"
- **Do not repeat its numbers as facts.** Example values (harmonic levels, path delays, tau and T0) are marked as examples in the fold-out. Real ones come from a data sheet or a report.
- **At most one per idea**, and not in place of an exercise. Nothing here is graded.

## Changing or adding one

- The maths lives in `site/src/lib/dsp/`, one file per subject, as pure functions. The `judge...` functions there write the verdict, so the words can be tested too.
- `node site/scripts/test-explorers.mjs` checks the maths against published values, against results computed with SciPy, and against brute force. It also reads every verdict over a wide sweep of settings. Add a known value for anything you add.
- **Verdicts follow the rules for limits:** name the likely cause and the next check, stay under 240 characters, and remember that too good is also wrong.
- `ui.tsx` has the frame, sliders, choices and tables. `Chart.tsx` draws the pictures at their real pixel size. Keep axes fixed while a slider moves, so the eye can follow the change.
- Keep one drag cheap: no FFT above 4096 points, no loop over more than about 50,000 steps.
- Register a new one in `index.tsx` here and in `site/src/theme/MDXComponents.tsx`, its name on a line of its own. The lesson checker reads that list.

| Constant | Value | From |
| --- | --- | --- |
| Gen 3 RF-ADC full scale | +1 dBm | DS926 |
| Gen 3 dual RF-ADC noise, small signals, typical | −154 dBFS/Hz | DS926, 5 GSPS tile |
| Decimation filter | flat to 0.4 of the output rate, 89 dB stop band | PG269 |
| RF-ADC stream | has a `tready` input and does not use it | PG269 |
| Real tone and floor in I/Q samples | 6.02 dB lower than in real samples | PG269 mixer equations, arithmetic |
| Global clock tree at 0.85 V | 775 MHz (-2), 667 MHz (-1) | DS926, BUFG |
| PS-PL AXI port clock | 333 MHz | DS926 |
| PS and PL DDR4 of the RFSoC 4x2 | 64 bits at 2400 MT/s | PYNQ base design of the board |
