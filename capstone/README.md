# The Tier 1 capstone core

A real-time spectrum analyzer in one module, `spectrum_core`, with the Python model that defines it and the tests that hold the two together. Every Tier 1 course (110, 120, 130, 140, 150, 160) builds the same instrument and passes the same six acceptance tests, so you can compare the flows.

The lesson version of this page, with the judging guide, is at [university.apexia-us.com/capstone](https://university.apexia-us.com/capstone).

**Status.** Checked in simulation, bit for bit against the model, and synthesized with Yosys. Not yet run through Vivado and not yet run on a board.

## What is here

| Path | What it is |
| --- | --- |
| `model/spectrum_model.py` | The golden model. It is the definition: an implementation is right when it returns these integers |
| `model/acceptance.py` | The six acceptance tests, run on a folder of captured data from any flow |
| `model/regs.py` | Register map and a small driver that works over PYNQ's `MMIO` or anything else with `read` and `write` |
| `model/make_tables.py` | Window and twiddle tables as `.mem` files, only needed if a tool cannot fill a ROM from `$cos` |
| `sw/spectrum_regs.h` | The register map for C and C++ |
| `rtl/spectrum_core.v` | The top level: ports and wiring, in plain Verilog so a Vivado block design accepts it |
| `rtl/*.sv` | Everything below it, in SystemVerilog |
| `tests/` | cocotb and pytest tests, and `mutate.py`, which breaks the RTL to test the tests |
| `synth.py` | Resource estimate with Yosys |

```bash
source .venv/bin/activate        # from S1 module 4, at the top of the repository
cd capstone
make test                        # lint, then model and RTL
make accept                      # the acceptance tests on simulated data: 6 of 6
make synth                       # Yosys estimate (several minutes)
```

## The signal chain

```text
RF-ADC 4915.2 MSPS -> mixer (NCO) -> decimate by 16 -> 307.2 MSPS I/Q, one sample per clock
  -> Hann window -> 4096-point FFT -> |X|^2 -> average 2^k frames -> RAM -> AXI4-Lite
```

| Point | Format | 0 dBFS is |
| --- | --- | --- |
| Input I, Q | 16-bit signed, Q1.15 | a complex tone of amplitude 1.0 |
| Window | 16-bit unsigned, Q0.16, periodic Hann; values that would round to 1.0 are held at 65535 | |
| FFT data | 24-bit signed, Q2.22 | 2^21, because the window halves a tone |
| Twiddles | 18-bit signed, Q2.16, so 1.0 is exactly 65536 | |
| Power | 48-bit unsigned, 44 fraction bits | 2^42 |
| Average | 64-bit unsigned, Q48.16 | 2^58 |

Rounding happens once after the window and once in each FFT stage, always half to even, from the full-length product. Nothing else loses a bit.

**Why Q2.22 and not Q1.23.** A complex sample with I and Q both at full scale has size √2. A twiddle can turn it until all of it is in I, so the FFT needs one bit above 1.0. With it, and with every stage halving its result, overflow is impossible for any input and any window up to 1.0, and the core has no saturation logic. The periodic Hann window alone would allow Q1.23: w[n] + w[n + N/2] = 1, so the first stage already brings every value to 0.71 or less. That would buy 6 dB of arithmetic noise, and it would break the day somebody tries the FFT without a window.

**Why the average needs no division in software.** Each power is shifted left by 16 − k before it is added. After 2^k frames the sum has grown by 2^k, so the word is always the mean times 2^16. Full scale is the same number for every averaging setting, and no bit is dropped.

## Ports

| Port | Width | Notes |
| --- | --- | --- |
| `aclk` | 1 | The sample clock, 307.2 MHz in the capstone. Everything runs on it |
| `aresetn` | 1 | Active low, synchronous to `aclk` |
| `s_axis_tdata` | 32 | I in bits 15:0, Q in bits 31:16 |
| `s_axis_tvalid` | 1 | |
| `s_axis_tready` | 1 | Always 1. The ADC cannot wait, so the core never asks it to |
| `overflow_in` | 1 | High for one clock, synchronous to `aclk`, when something in front of the core loses a sample, such as a FIFO. Tie to 0 if nothing can |
| `s_axi_*` | | AXI4-Lite slave, 32-bit data, 16-bit address |
| `irq` | 1 | The same as STATUS bit 1, done. High from the end of a run until the next start |

Parameter `N`: FFT length, a power of two from 16 to 4096. The register map is the same; the power window gets shorter.

## Register map

AXI4-Lite, 32-bit registers, byte addresses.

| Address | Name | Access | What it holds |
| --- | --- | --- | --- |
| `0x0000` | ID | R | `0x53504543`, "SPEC" |
| `0x0004` | CTRL | W | Bit 0: start a run, ignored while busy. Bit 1: soft reset, which wins if both are set. Reads 0 |
| `0x0008` | AVG_LOG2 | RW | k, 0 to 16. A larger number is stored as 16. A change during a run waits for the next one |
| `0x000C` | STATUS | R | Bit 0 busy, bit 1 done, bit 2 overflow seen at this core's input, bit 3 input gap seen |
| `0x0010` | FRAMES | R | Frames averaged so far in this run. Stays at 2^k when the run is done |
| `0x0014` | PEAK_BIN | R | Bin with the most power in the last finished run; the lowest of them if there is a tie |
| `0x1000` to `0x8FFF` | POWER | R | 4096 averaged powers of 64 bits, bin 0 first, low word first. Reads 0 unless done is 1 |

Four rules that matter to software:

- **Bits 2 and 3 are sticky.** Only a soft reset clears them, so one look after an hour of runs covers the hour.
- **Input overflow** means a sample of a run was at the end of its range (I or Q at 0x7FFC or above, or at or below −0x7FFD, in the 14 bits the ADC fills), or `overflow_in` was high. **Input gap** means a clock inside a run had no sample. Waiting for the first sample is not a gap.
- **Neither bit watches the converter.** One real tone reaches only half of full scale in I and Q, even when it clips the ADC, so bit 2 stays 0: watch the RF Data Converter's own `over_range` flag for that. Its output is asynchronous, so synchronize it before you connect it to `overflow_in`, and it stays high until it is cleared. And bit 3 sees only `tvalid`. If the converter's FIFO slips because its clocks do not match, the IP raises its FIFO interrupt, and PG269 does not say that `tvalid` drops.
- **A soft reset** stops the run and clears done, FRAMES, PEAK_BIN and both sticky bits. It keeps AVG_LOG2.

```python
import sys; sys.path.insert(0, 'capstone/model')
import regs, spectrum_model as model
from pynq import MMIO

spec = regs.Spectrum(MMIO(base_address, 0x10000))    # checks the ID
s = model.spectrum(spec.measure(avg_log2=8))         # s.mhz, s.dbfs, lowest frequency first
```

## How long a run takes

From the first sample to done: 4096 × 2^k + 4200 clocks. The 4200 are the 4095 samples it takes to push the last frame out of the FFT, and 105 registers. A test counts them.

| AVG_LOG2 | Averages | Samples used | First sample to done | Scatter of the floor |
| --- | --- | --- | --- | --- |
| 0 | 1 | 13.33 µs | 27.0 µs | 5.6 dB |
| 4 | 16 | 213.3 µs | 227 µs | 1.1 dB |
| 8 | 256 | 3.413 ms | 3.427 ms | 0.27 dB |
| 10 | 1024 | 13.65 ms | 13.67 ms | 0.14 dB |
| 16 | 65536 | 873.8 ms | 873.8 ms | 0.017 dB |

Inside a run no sample is lost. Between runs the core is blind: for one frame while the FFT empties, and then for as long as your software takes to read the result and start again.

## Putting it in a Vivado design

Written from AMD's documentation and not yet run in Vivado.

1. Add every file in `rtl/`. Put `spectrum_core` in the block design with *Add Module*. The top level is a `.v` file on purpose: a module reference [does not accept SystemVerilog at its top level](https://docs.amd.com/r/en-US/ug994-vivado-ip-subsystems/Limitations-of-the-Module-Reference-Feature).
2. Set the ADC in the RF Data Converter IP to real input, I/Q output, fine mixer, decimation 16 and one sample per AXI4-Stream cycle. Its stream clock is then 4915.2 / 16 = 307.2 MHz. I and Q arrive on two streams: join them into one 32-bit word with I in the low half. In AMD's base overlay for the RFSoC 4x2, the converter block for ADC_A (tile 226, block 1, receiver 3) has I on `m22_axis` and Q on `m23_axis`.
3. Run `aclk` from the clock that reads those streams. Let a SmartConnect bring the processor's AXI4-Lite bus into that clock domain, and give the slave a 64 KB address range.
4. The window and twiddle ROMs are computed at elaboration with `$cos` and `$sin` in an `initial` block. **Nobody has tried this in Vivado, and UG901 points both ways:** it [lists both functions and `$rtoi` as supported](https://docs.amd.com/r/en-US/ug901-vivado-synthesis/Verilog-System-Tasks-and-Functions), and its SystemVerilog chapter says that real numbers may only be used as parameter values and that operators with real operands are not supported. The safe way is the tables: run `make tables`, add `build/tables/*.mem` to the project and define `SPECTRUM_TABLE_FILES`. A test checks that both ways give the same results. Whichever you use, open the synthesized design and look at the contents of one ROM: a ROM that failed to fill reads zero, and so does every spectrum.

Timing at 307.2 MHz leaves 3.26 ns per clock. The board files of the RFSoC 4x2 target a −2 part. What the code does about it:

- **Multipliers** have registers at their inputs, after the product and after the sum, so each fits a DSP slice with its pipeline registers in use. DS926 lets such a slice run at 775 MHz in a −2 and 645 MHz in a −1.
- **Block RAMs** are read through two registers in a row, in the same module, and the first one drives nothing but the second. That is what UG949 asks for, so that Vivado can put the second register inside the RAM. In the Yosys netlist every used block RAM output drives exactly one flip-flop. A −2 block RAM then needs 0.29 ns to deliver its data, and 1.02 ns without that register.
- **Carry chains:** in the Yosys netlist no path has more than one wide addition or comparison between registers. The longest are the 64-bit sum (eight CARRY8 in a row, `averager.sv`), the 48-bit power sum (six, `power_calc.sv`) and the 76-bit peak comparison (five, then the clock enables of 76 flip-flops, `averager.sv`). Look there first if timing fails, and at the fan-out of the last one.

This is a count, not a timing result. Only Vivado can say that it closes.

## Resources

| Resource | `spectrum_core`, N = 4096 | Share of an XCZU48DR | Where it goes |
| --- | --- | --- | --- |
| LUTs | 5,631 | 1.3% | 943 of them are memory: short delays and the small feedback RAMs |
| Flip-flops | 9,148 | 1.1% | Pipeline registers |
| Block RAM (36 Kb) | 20.5 | 1.9% | Average 8, window 2, FFT feedback 6.5, twiddles 4 |
| DSP slices | 46 | 1.1% | Ten FFT stages × 4, window 2, power 4 |

These are **Yosys estimates**, not Vivado results. They cover the core alone, without the RF Data Converter, SmartConnect or anything else in the design. Expect Vivado to report far fewer flip-flops: Yosys leaves the output registers of the block RAMs and all the pipeline registers of the DSP slices outside them, and Vivado can move both in.

The DSP and block RAM counts can be checked by hand, and it is worth doing once: 2048 × 50 bits of feedback memory is three RAMs, because a block RAM 2048 deep is 18 bits wide.

## The acceptance tests

`model/acceptance.py` reads a folder with a `capture.json` and one raw file per spectrum, the 32768 bytes of the power window as they sit in memory. `Capture` writes that folder from Python:

```python
import acceptance

cap = acceptance.Capture(flow='c110-pynq', nco_mhz=1228.8)
cap.identity(spec.bus.read(regs.ID))
# 1300 MHz from DAC_A at gain 0.25. lab is what this read on the base overlay, with the same cable:
#   python3 measure.py --board --tone 1300 --gain 0.25 --tx 1 --rx 3
cap.tone(spec.measure(8), lab_101_dbfs=lab)
# two tones, 1299.85 and 1300.15 MHz, through a combiner
cap.two_tones(spec.measure(8), mhz=(1299.85, 1300.15))
# transmitters off, 50 ohm terminator on ADC_A. Expect about -109 dBFS per bin: the page on the site says why
cap.floor(spec.measure(0), spec.measure(8), known_spurs_mhz=(1228.8,))
cap.soak(*spec.soak(60))
cap.save('my-capture')
```

```bash
python3 model/acceptance.py my-capture
```

From C, `fwrite` the window to `tone.u64`, `two_tones.u64`, `floor_1.u64` and `floor_256.u64`, and write `capture.json` by hand. `make accept` leaves an example in `build/demo`.

| Test | Passes when |
| --- | --- |
| 1. ID | It reads `0x53504543` |
| 2. Tone | The strongest bin is within 75 kHz of 1300 MHz and within 1 dB of the 101 module 8 lab |
| 3. Resolution | Two tones 300 kHz apart show two peaks with a dip of 10 dB or more |
| 4. Averaging | 256 averages cut the scatter 16 times, within 15 %, and move the mean floor less than 0.5 dB |
| 5. Floor | The median level stays within 3 dB across the passband, and no line stands out that you have not named in `known_spurs_mhz` |
| 6. No gaps | STATUS bit 3 is 0 after 60 s of runs |

`python3 model/acceptance.py --list-faults` lists seven ways to break the instrument. `--simulate somewhere --fault iq-swapped` shows what one of them looks like to the tests.

## Using the model from another flow

`python3 model/spectrum_model.py --avg-log2 1 --vectors build/vectors` writes `samples.txt`, `fft.txt` and `power.txt` as plain decimal numbers. Read them from a C++ testbench for HLS, a VHDL or SystemVerilog testbench, or MATLAB. If your flow controls the arithmetic, match `power.txt` exactly. If it uses a library FFT with its own rounding, compare levels instead: 0.1 dB on a tone is a fair limit, and the floor of the arithmetic itself should stay below about −125 dBFS per bin.

## What the tests cover

- Full-range noise, tones on both sides of the NCO, the largest inputs there are, all zeros, and a single last bit, at N = 64, 256 and 4096, compared with the model bit for bit.
- Frames back to back, gaps of any length, a run that starts in a moving stream, runs one after another, and a soft reset at four points of a run.
- 65536 frames of the largest possible power, in the averager alone.
- Every register, byte strobes, write address and data in either order, a slow master, and the five bus channels each at a random pace with reads and writes at the same time.
- `make mutate` makes 34 separate changes to the RTL, one at a time, and the tests catch all of them. They did not at first: a start written during a run slipped through, because the test wrote it before the averager had begun.

**Testing your own RTL.** The tests in `tests/tb_core.py` touch only the ports of `spectrum_core`, so they work on anything with the same ports. Point them at another folder of Verilog or SystemVerilog with `RTL=path/to/your/rtl python3 -m pytest tests/test_rtl.py -k test_core`.

What no test here can tell you: whether it meets timing in Vivado, and what a real converter does to it.
