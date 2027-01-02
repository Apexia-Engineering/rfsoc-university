// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Checks the maths behind the explorers (site/src/lib/dsp) against published values, against SciPy
// results computed separately, and against brute force. No packages needed.
//
//   node site/scripts/test-explorers.mjs        (before Node 22.18 add --experimental-strip-types)
import * as alias from '../src/lib/dsp/alias.ts';
import * as axis from '../src/lib/dsp/axis.ts';
import * as cascade from '../src/lib/dsp/cascade.ts';
import * as chan from '../src/lib/dsp/channelizer.ts';
import * as cic from '../src/lib/dsp/cic.ts';
import {db20, fft, num, rng, short} from '../src/lib/dsp/common.ts';
import * as fifo from '../src/lib/dsp/fifo.ts';
import * as fir from '../src/lib/dsp/fir.ts';
import * as floor from '../src/lib/dsp/floor.ts';
import * as jitter from '../src/lib/dsp/jitter.ts';
import * as quant from '../src/lib/dsp/quantize.ts';
import * as rate from '../src/lib/dsp/throughput.ts';
import * as timing from '../src/lib/dsp/timing.ts';
import * as win from '../src/lib/dsp/windows.ts';

let checks = 0;
const failures = [];
const ok = (cond, what) => {
  checks++;
  if (!cond) failures.push(what);
};
const near = (got, want, tol, what) => ok(Math.abs(got - want) <= tol, `${what}: got ${got}, want ${want} within ${tol}`);
const same = (got, want, what) => ok(JSON.stringify(got) === JSON.stringify(want), `${what}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);

// ---------- helpers
{
  const u = rng(3);
  const re = Float64Array.from({length: 64}, () => u() - 0.5);
  const im = Float64Array.from({length: 64}, () => u() - 0.5);
  const a = re.slice();
  const b = im.slice();
  fft(a, b);
  let worst = 0;
  for (let k = 0; k < 64; k++) {
    let sr = 0;
    let si = 0;
    for (let n = 0; n < 64; n++) {
      const p = (-2 * Math.PI * k * n) / 64;
      sr += re[n] * Math.cos(p) - im[n] * Math.sin(p);
      si += re[n] * Math.sin(p) + im[n] * Math.cos(p);
    }
    worst = Math.max(worst, Math.hypot(a[k] - sr, b[k] - si));
  }
  ok(worst < 1e-12, `FFT against a direct DFT: worst error ${worst}`);
  same([num(-0.04, 1), num(-3.25, 1), short(4915.2), short(300), short(0.05)], ['0.0', '−3.3', '4915.2', '300', '0.05'], 'number formatting');
}

// ---------- alias
{
  const fs = 4915.2;
  near(alias.fold(3500, fs), 1415.2, 1e-9, 'F5 example: 3.5 GHz at 4.9152 GSPS');
  same([1000, 3500, 5600].map((f) => alias.zoneOf(f, fs)), [1, 2, 3], 'zones');
  near(alias.wrap(3000, fs), -1915.2, 1e-9, 'wrap above fs/2');
  // The folded frequency must agree with the peak of an FFT of the sampled tone.
  for (const f of [300, 2000, 2700, 3500, 4800, 5300, 5990]) {
    const n = 4096;
    const re = Float64Array.from({length: n}, (_, i) => Math.cos(2 * Math.PI * (f / fs) * i) * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / n)));
    const im = new Float64Array(n);
    fft(re, im);
    let best = 0;
    for (let k = 1; k < n / 2; k++) if (Math.hypot(re[k], im[k]) > Math.hypot(re[best], im[best])) best = k;
    near((best * fs) / n, alias.fold(f, fs), fs / n, `FFT peak of a ${f} MHz tone`);
  }
  // The base overlay of the RFSoC 4x2: NCO at -1228.8 MHz and decimation by 2.
  const base = {fs, tone: 1500, nco: -1228.8, decim: 2};
  const [t, h2, h3] = alias.toneLines(base);
  near(t.out[0].f, 271.2, 1e-9, 'base overlay: 1500 MHz lands at +271.2 MHz');
  same([t.out[0].fate, t.out[1].fate], ['kept', 'rejected'], 'base overlay: the image is filtered out');
  near(h2.seen, 1915.2, 1e-9, 'second harmonic folds to 1915.2');
  near(h3.seen, 415.2, 1e-9, 'third harmonic folds to 415.2');
  near(alias.decimatorDb(0.5 * 2457.6, 2457.6, 2), -6.02, 0.01, 'decimator is 6 dB down at its output Nyquist edge');
  same(
    [base, {...base, tone: 1228.8}, {...base, tone: 2457.6}, {...base, tone: 2440}, {...base, tone: 1400, decim: 8}, {...base, tone: 50, decim: 2, nco: 0, fs: 1000}].map((s) => alias.judgeAlias(s).verdict),
    ['right', 'wrong', 'wrong', 'suspicious', 'right', 'right'],
    'alias verdicts',
  );
  ok(/Harmonic 3 lands on top/.test(alias.judgeAlias({...base, tone: 1228.8}).why), 'fs/4 puts the third harmonic on the tone');
  ok(!/zone edge/.test(alias.judgeAlias({...base, tone: 50, nco: 0}).why), 'a low tone is far from the next zone: 0 Hz is not a zone edge');
  ok(/removes the tone/.test(alias.judgeAlias({...base, tone: 1900, decim: 8}).why), 'a tone outside the decimated band is gone');
}

// ---------- windows (Harris 1978; SciPy get_window and a 64-times padded FFT)
{
  near(win.scallopingDb('rect'), 3.9224, 0.001, 'rectangular scalloping');
  near(win.scallopingDb('hann'), 1.4236, 0.001, 'Hann scalloping');
  near(win.scallopingDb('bh4'), 0.8256, 0.001, 'Blackman-Harris scalloping');
  near(win.enbw('hann'), 1.5, 1e-12, 'Hann noise bandwidth');
  near(win.enbw('bh4'), 2.00435, 1e-4, 'Blackman-Harris noise bandwidth');
  const side = (w, lobe) => Math.max(...Array.from({length: 2000}, (_, i) => win.windowResponseDb(w, lobe + i / 100)));
  near(side('rect', 1), -13.26, 0.02, 'rectangular side lobe');
  near(side('hann', 2), -31.47, 0.02, 'Hann side lobe');
  near(side('bh4', 4), -92.01, 0.05, 'Blackman-Harris side lobe');
  near(win.windowResponseDb('hann', 12.25), -78.18, 0.05, 'Hann, 12.25 bins out');
  for (const w of ['rect', 'hann', 'bh4']) {
    near(win.windowResponseDb(w, win.WINDOWS[w].merge / 2), -6.02, 0.05, `${w}: 6 dB width`);
    const s = {win: w, offset: 0.3, spacing: 20, level2: -40};
    const p = win.twoTones(s);
    const n = win.windowNumbers(s);
    near(p.bins[100 - p.lo], n.reads1, 0.15, `${w}: first tone, FFT against formula`);
    ok(p.bins.length * p.pad - (p.pad - 1) === p.fine.length, `${w}: bins and fine curve line up`);
    near(p.fine[(100 - p.lo) * p.pad], p.bins[100 - p.lo], 1e-9, `${w}: same value on the bin`);
  }
  same(
    [
      {win: 'hann', offset: 0.2, spacing: 12, level2: -60},
      {win: 'rect', offset: 0.4, spacing: 12, level2: -60},
      {win: 'hann', offset: 0.5, spacing: 12, level2: -40},
      {win: 'bh4', offset: 0, spacing: 2.5, level2: -3},
      {win: 'bh4', offset: 0, spacing: 3, level2: -3},
      {win: 'rect', offset: 0, spacing: 12, level2: -90},
    ].map((s) => win.judgeWindow(s).verdict),
    ['right', 'wrong', 'suspicious', 'wrong', 'suspicious', 'right'],
    'window verdicts',
  );
  ok(/second tone falls between/.test(win.judgeWindow({win: 'rect', offset: 0, spacing: 20.5, level2: -5}).why), 'scalloping of the second tone is named too');
}

// ---------- quantization
{
  near(quant.idealSnr(12), 74.0, 0.01, '12 bits give 74.0 dB');
  near(quant.idealSnr(14), 86.05, 0.01, '14 bits give 86.0 dB');
  for (const bits of [6, 8, 10, 12, 14, 16]) {
    const r = quant.quantizeSine({bits, level: -1, rounding: 'nearest'});
    near(r.sinad, 6.0206 * bits + 1.761 - 1, 0.5, `${bits} bits at -1 dBFS follow 6.02N + 1.76`);
    near(r.dcLsb, 0, 0.02, `${bits} bits: rounding adds no offset`);
  }
  const f = quant.quantizeSine({bits: 12, level: -1, rounding: 'floor'});
  near(f.dcLsb, -0.5, 0.02, 'dropping bits costs half a step of offset');
  near(f.sinad, 73.0, 0.4, 'dropping bits leaves the noise as it was');
  const z = quant.quantizeSine({bits: 12, level: -1, rounding: 'zero'});
  near(z.sinad - f.sinad, -1.95, 0.4, 'rounding toward zero costs about 2 dB');
  near(z.spectrum[3 * quant.Q_CYCLES], db20((0.5 * 4) / (3 * Math.PI) / 2048), 1, 'its third harmonic is that of a half-step square wave');
  const noise = quant.quantizeSine({bits: 12, level: -1, rounding: 'nearest'});
  const bins = noise.spectrum.filter((_, k) => k > 0 && k !== quant.Q_CYCLES).map((d) => 10 ** (d / 10));
  near(10 * Math.log10(bins.reduce((s, v) => s + v, 0) / bins.length), noise.floor, 0.4, 'mean noise bin against the formula');
  const part = (odd) => bins.filter((_, i) => i % 2 === odd).reduce((t, v) => t + v, 0);
  near(10 * Math.log10(part(0) / part(1)), 0, 1, 'odd and even bins hold the same noise');
  near(noise.spectrum[quant.Q_CYCLES], -1, 0.01, 'the tone reads its own level');
  same(
    [
      {bits: 12, level: -1, rounding: 'nearest'},
      {bits: 12, level: 3, rounding: 'nearest'},
      {bits: 12, level: 0, rounding: 'nearest'},
      {bits: 8, level: -60, rounding: 'nearest'},
      {bits: 12, level: -1, rounding: 'floor'},
      {bits: 12, level: -66, rounding: 'nearest'},
    ].map((s) => quant.judgeQuantize(s).verdict),
    ['right', 'wrong', 'suspicious', 'wrong', 'suspicious', 'suspicious'],
    'quantization verdicts',
  );
  // Below a step, the three ways of rounding differ: nearest and toward zero give silence, floor a square wave of -1 and 0.
  const tiny = (amp, rounding) => quant.quantizeSine({bits: 12, level: 20 * Math.log10(amp / 2048), rounding});
  same([tiny(0.45, 'nearest'), tiny(0.55, 'nearest'), tiny(0.95, 'zero'), tiny(1.05, 'zero'), tiny(0.01, 'floor')].map((r) => r.silent), [true, false, true, false, false], 'where each rounding goes silent');
  near(tiny(0.01, 'floor').dcLsb, -0.5, 0.01, 'a tiny sine with its bits dropped is a square wave of -1 and 0');
}

// ---------- FIR (scipy.signal.firwin with a Kaiser window, beta 8)
{
  const h = fir.designLowpass(63, 0.25);
  near(h[31], 0.4999999672451619, 1e-10, 'firwin centre tap');
  near(h[30], 0.31707287210093404, 1e-10, 'firwin next tap');
  near(h[28], -0.10244250878154293, 1e-10, 'firwin third tap');
  near(h[0], -2.4015252436811136e-5, 1e-12, 'firwin first tap');
  near(fir.KAISER_ATTEN, 81.3, 0.05, 'Kaiser attenuation for beta 8');
  const n = fir.firNumbers({taps: 64, cutoff: 0.1, bits: 18});
  near(n.attenIdeal, 80.97, 0.3, 'stop band of the unrounded filter, as SciPy finds it');
  near(n.ideal[Math.round(0.1 * 4096)], -6.02, 0.1, 'the cutoff is the 6 dB point');
  const taps = quantTaps(8);
  ok(Math.max(...taps.map(Math.abs)) === 127, 'the largest 8-bit coefficient is 127');
  ok(taps.every((v, i) => v === taps[taps.length - 1 - i]), 'rounding keeps the filter symmetric');
  // Each coefficient bit is worth about 6 dB once rounding sets the stop band.
  const a8 = fir.firNumbers({taps: 128, cutoff: 0.1, bits: 8}).atten;
  const a12 = fir.firNumbers({taps: 128, cutoff: 0.1, bits: 12}).atten;
  near((a12 - a8) / 4, 6, 1.6, 'dB per coefficient bit');
  same(
    [{taps: 64, cutoff: 0.2, bits: 16}, {taps: 8, cutoff: 0.05, bits: 16}, {taps: 64, cutoff: 0.49, bits: 16}, {taps: 64, cutoff: 0.2, bits: 6}, {taps: 64, cutoff: 0.2, bits: 11}].map((s) => fir.judgeFir(s).verdict),
    ['right', 'wrong', 'wrong', 'wrong', 'suspicious'],
    'FIR verdicts',
  );
  function quantTaps(bits) {
    return fir.quantizeTaps(fir.designLowpass(63, 0.25), bits);
  }
}

// ---------- CIC (Hogenauer 1981, tables I and II, large rate change)
{
  const big = {r: 512, m: 1};
  for (const [n, droop, al] of [[1, 0.22, 17.1], [2, 0.45, 34.3], [3, 0.67, 51.4], [4, 0.9, 68.5]]) {
    const c = cic.cicNumbers({...big, n, band: 1 / 8});
    near(c.droop, droop, 0.01, `CIC droop, ${n} stages, band 1/8`);
    near(c.alias, al, 0.1, `CIC alias rejection, ${n} stages, band 1/8`);
  }
  near(cic.cicNumbers({...big, n: 4, band: 1 / 4}).droop, 3.65, 0.01, 'CIC droop, 4 stages, band 1/4');
  near(cic.cicDb(0.25 / 8, {r: 8, n: 4, m: 1}), -3.5926, 1e-3, 'CIC R=8 N=4 against its polynomial, passband');
  near(cic.cicDb(0.75 / 8, {r: 8, n: 4, m: 1}), -41.3143, 1e-3, 'CIC R=8 N=4 against its polynomial, alias band');
  same([cic.cicNumbers({r: 8, n: 4, m: 1, band: 0.1}).growth, cic.cicNumbers({r: 10, n: 3, m: 1, band: 0.1}).growth, cic.cicNumbers({r: 8, n: 5, m: 2, band: 0.1}).growth], [12, 10, 20], 'CIC word growth');
  // The worst alias anywhere in the band, by brute force. With M = 2 it is not always at the edge.
  for (const s of [{r: 92, n: 3, m: 2, band: 0.41}, {r: 16, n: 5, m: 1, band: 0.3}, {r: 7, n: 2, m: 2, band: 0.3}]) {
    let worst = Infinity;
    for (let k = 1; k <= s.r / 2; k++) for (let d = -s.band; d <= s.band; d += 0.0005) if ((k + d) / s.r <= 0.5) worst = Math.min(worst, -cic.cicDb((k + d) / s.r, s));
    near(cic.cicNumbers(s).alias, worst, 0.1, `CIC worst alias for ${JSON.stringify(s)}`);
  }
  ok(/zero of the filter/.test(cic.judgeCic({r: 16, n: 6, m: 2, band: 0.5}).why), 'a band that ends at a zero is called out');
  // Brute force: a full-scale constant must settle at the gain.
  let acc = [0, 0, 0];
  let comb = [0, 0, 0];
  let out = 0;
  for (let i = 0; i < 80; i++) {
    let v = 1;
    acc = acc.map((a) => (v = a + v));
    if (i % 8 === 7) {
      let c = acc[2];
      comb = comb.map((d) => {
        const next = c;
        c -= d;
        return next;
      });
      out = c;
    }
  }
  ok(out === cic.cicNumbers({r: 8, n: 3, m: 1, band: 0.1}).gain, `CIC gain by simulation: ${out}`);
  same([{r: 16, n: 5, m: 1, band: 0.1}, {r: 16, n: 2, m: 1, band: 0.3}, {r: 64, n: 6, m: 1, band: 0.05}, {r: 16, n: 5, m: 1, band: 0.2}].map((s) => cic.judgeCic(s).verdict), ['right', 'wrong', 'suspicious', 'suspicious'], 'CIC verdicts');
}

// ---------- jitter
{
  near(jitter.jitterSnr(1000, 100), 64.04, 0.01, '100 fs at 1 GHz allows 64.0 dB');
  near(jitter.jitterSnr(100, 1000), 64.04, 0.01, 'ten times slower allows ten times the jitter');
  near(jitter.combineSnr(60, 60), 56.99, 0.01, 'two equal noises cost 3 dB');
  near(jitter.enobOf(74), 12, 0.01, '74 dB is 12 bits');
  const s = {jitter: 100, fin: 1000, enob: 10};
  near(jitter.jitterSnr(jitter.crossover(s), 100), jitter.snrOfEnob(10), 1e-9, 'crossover frequency');
  same([{jitter: 50, fin: 500, enob: 9.7}, {jitter: 100, fin: 1500, enob: 10}, {jitter: 1000, fin: 3000, enob: 12}].map((x) => jitter.judgeJitter(x).verdict), ['right', 'suspicious', 'wrong'], 'jitter verdicts');
  same([75, 58, 50, 30].map((m) => jitter.judgeReading({jitter: 100, fin: 1000, enob: 9.7}, m).verdict), ['wrong', 'right', 'suspicious', 'wrong'], 'SNR reading verdicts');
  ok(/Impossible/.test(jitter.judgeReading({jitter: 100, fin: 1000, enob: 9.7}, 66).why), 'an SNR above the clock limit is impossible');
}

// ---------- receive chain (same chain computed in linear units with Python)
{
  const stages = [
    {name: 'Filter', gain: -1.5, nf: 1.5, iip3: 60},
    {name: 'LNA', gain: 20, nf: 1.5, iip3: 10},
    {name: 'Filter', gain: -2, nf: 2, iip3: 60},
    {name: 'Amplifier', gain: 15, nf: 4, iip3: 20},
    {name: 'Cable', gain: -1, nf: 1, iip3: 60},
  ];
  const s = {stages, input: -50, bw: 20, adcNsd: -154};
  const c = cascade.chain(s);
  near(cascade.KT, -173.975, 0.001, 'kT at 290 K');
  near(c.gain, 30.5, 1e-9, 'cascade gain');
  near(c.nf, 3.0911, 1e-3, 'cascade noise figure');
  near(c.iip3, 2.8486, 1e-3, 'cascade IIP3');
  near(cascade.adcNoiseFigure(-154), 20.975, 0.001, 'noise figure of the ADC');
  near(c.dbfs, -20.5, 1e-9, 'level at the ADC');
  near(c.nodes[4].noise, -173.975 + 3.0911 + 30.5 + 73.0103, 1e-3, 'noise at the ADC in 20 MHz');
  // Two attenuators in a row behave as one.
  const pad = (a) => ({name: 'pad', gain: -a, nf: a, iip3: 100});
  near(cascade.chain({...s, stages: [pad(3), pad(4)]}).nf, 7, 1e-9, 'noise figure of a pad is its loss');
  const alone = cascade.chain({...s, stages: []});
  near(alone.system, 20.975, 0.001, 'the ADC alone sets the noise figure without a front end');
  ok(/No part at room temperature/.test(cascade.judgeChain({...s, stages: [{name: 'Filter', gain: -3, nf: 1, iip3: 60}, ...stages.slice(1)]}).why), 'a loss without its noise figure is impossible');
  const hot = {...s, input: -28};
  same([s, {...s, input: -20}, hot, {...s, stages: stages.slice(0, 1)}, {...s, stages: [pad(10), ...stages.slice(1)]}].map((x) => cascade.judgeChain(x).verdict), ['right', 'wrong', 'wrong', 'suspicious', 'suspicious'], 'chain verdicts');
}

// ---------- timing
{
  const p = {period: 3.255, tcq: 0.08, levels: 5, lut: 0.1, net: 0.3, setup: 0.03, skew: 0, uncertainty: 0.035};
  const r = timing.slack(p);
  near(r.slack, 3.255 - 0.035 - 0.03 - (0.08 + 0.5 + 1.8), 1e-9, 'setup slack');
  near(timing.slack({...p, period: 1000 / r.fmax}).slack, 0, 1e-9, 'at Fmax the slack is zero');
  near(timing.slack({...p, skew: 0.2}).slack - r.slack, 0.2, 1e-9, 'positive skew helps setup');
  same([p, {...p, levels: 9}, {...p, period: 1.2, levels: 0}, {...p, levels: 7}, {...p, skew: 0.5}].map((s) => timing.judgeSlack(s).verdict), ['right', 'wrong', 'wrong', 'suspicious', 'suspicious'], 'slack verdicts');
  const m = {fclk: 500, fdata: 100, tau: 100, t0: 100, stages: 2, lost: 0.3};
  near(timing.mtbfLog10(m), Math.log10(Math.exp(17) / (100e-12 * 500e6 * 100e6)), 1e-9, 'MTBF against the formula');
  near(timing.mtbfLog10({...m, stages: 3}) - timing.mtbfLog10(m), 17 / Math.LN10, 1e-9, 'a third stage multiplies it by exp(17)');
  same([timing.timeWords(0), timing.timeWords(Math.log10(7200)), timing.timeWords(Math.log10(timing.YEAR_S * 5000)), timing.timeWords(Math.log10(timing.YEAR_S) + 20), timing.timeWords(60), timing.timeWords(Math.log10(timing.YEAR_S * 1.2))], ['1 s', '2 hours', '5 thousand years', '10^20 years', 'over 10^30 years', '1 year'], 'times in words');
  same([m, {...m, stages: 1}, {...m, stages: 3, fdata: 1}, {...m, stages: 4}].map((s) => timing.judgeMtbf(s).verdict), ['wrong', 'wrong', 'suspicious', 'right'], 'MTBF verdicts');
}

// ---------- FIFO
{
  const u = rng(11);
  for (let i = 0; i < 200; i++) {
    const s = {write: 20 + Math.floor(u() * 500), read: 20 + Math.floor(u() * 500), burst: 16 + Math.floor(u() * 1500), gap: Math.floor(u() * 3000), depth: 1e9};
    if ((s.write * s.burst) / (s.burst + s.gap) > s.read) continue;
    const r = fifo.runFifo(s);
    near(r.peak, fifo.neededDepth(s), 1, `deepest fill against B(1 - r/w) for ${JSON.stringify(s)}`);
    ok(r.lost === 0, 'an endless FIFO loses nothing');
  }
  const s = {write: 300, read: 200, burst: 900, gap: 600, depth: 512};
  ok(fifo.neededDepth(s) === 300, 'burst of 900 at 3:2 needs 300');
  const over = fifo.runFifo({...s, depth: 256});
  ok(over.peak === 256 && over.lost > 0, 'a FIFO that is too small fills up and loses samples');
  ok(over.level.length <= 361, 'the picture stays small');
  same([s, {...s, depth: 256}, {...s, gap: 300}, {...s, gap: 460}, {...s, depth: 310}, {...s, depth: 8192}].map((x) => fifo.judgeFifo(x).verdict), ['right', 'wrong', 'wrong', 'suspicious', 'suspicious', 'suspicious'], 'FIFO verdicts');
}

// ---------- AXI4-Stream
{
  const u = rng(5);
  for (let i = 0; i < 200; i++) {
    const pattern = Array.from({length: 8}, () => (u() < 0.5 ? 1 : 0));
    for (const mode of ['steady', 'gaps']) {
      const {cycles} = axis.runAxis(pattern, mode, 40);
      ok(axis.violations(cycles).length === 0, `${mode} source keeps the rules for ${pattern}`);
      const n = axis.axisNumbers(cycles);
      ok(n.missing === 0 && n.got.every((v, j) => v === j), `${mode} source delivers every word once for ${pattern}`);
      ok(n.beats + n.stalls + n.idle === 40, 'every clock is a beat, a stall or idle');
    }
  }
  const free = axis.runAxis([1, 0, 1, 1], 'free', 8).cycles;
  same(axis.axisNumbers(free).got, [0, 2, 3, 4, 6, 7], 'a source that cannot wait loses what it was not allowed to send');
  same(axis.violations(free)[0], {cycle: 2, kind: 'data', was: 1, now: 2}, 'and the check finds the cycle');
  ok(axis.violations(axis.runAxis([0, 0, 1, 1], 'drops', 8).cycles)[0].kind === 'valid', 'taking valid back is found');
  same([axis.runAxis([1, 1, 0, 1], 'steady', 12), axis.runAxis([1, 0, 1, 1], 'free', 12), axis.runAxis([0], 'steady', 12)].map((s) => axis.judgeAxis(s.cycles).verdict), ['right', 'wrong', 'suspicious'], 'stream verdicts');
}

// ---------- throughput
{
  const s = {rate: 4915.2, bits: 16, iq: true, decim: 2, channels: 1, clock: 307.2, width: 256, path: 'stream'};
  const t = rate.throughput(s);
  near(t.need, 78.6432, 1e-9, 'one base overlay channel is 78.6 Gb/s');
  near(t.samplesPerClock, 8, 1e-12, '8 samples per clock');
  near(t.links[0].peak, 78.6432, 1e-9, 'a 256-bit stream at 307.2 MHz carries exactly that');
  near(rate.DDR4_PEAK, 153.6, 1e-9, '64-bit DDR4-2400');
  near(rate.ETH_PAYLOAD, 99.2, 0.05, 'payload share of 100G Ethernet');
  near(t.links[2].peak, 39.3216, 1e-9, 'one 128-bit PS port at 307.2 MHz');
  same([s, {...s, path: 'ps'}, {...s, channels: 2, width: 512, path: 'pl'}, {...s, path: 'eth'}, {...s, channels: 4, width: 1024, path: 'pl'}].map((x) => rate.judgeThroughput(x).verdict), ['right', 'wrong', 'wrong', 'right', 'wrong'], 'throughput verdicts');
  same(['ps', 'pl'].map((path) => rate.judgeThroughput({...s, rate: 4400, decim: path === 'ps' ? 4 : 1, bits: path === 'ps' ? 16 : 14, width: 1024, path}).verdict), ['suspicious', 'suspicious'], 'a link above its planning share, but below its peak');
}

// ---------- channelizer (same prototype evaluated with NumPy)
{
  const r = chan.makeResponse(64, 4);
  near(r(0), 0, 1e-9, 'channel centre');
  near(r(0.5), -6.0768, 1e-3, 'channel edge, 4 taps');
  near(r(1), -50.2458, 1e-3, 'next channel centre, 4 taps');
  near(r(1.5), -68.9038, 1e-3, 'one and a half channels, 4 taps');
  const fft1 = chan.makeResponse(64, 1);
  near(fft1(0.5), -3.92, 0.01, 'one tap per channel scallops like a plain FFT');
  near(fft1(1.43), -13.26, 0.05, 'and has its side lobes');
  near(chan.makeResponse(1024, 8)(0.5), chan.makeResponse(64, 8)(0.5), 1e-9, 'the shape does not depend on the channel count');
  const direct = (m, p, d) => {
    const h = chan.prototype(m, p);
    const mid = (h.length - 1) / 2;
    let v = 0;
    let sum = 0;
    h.forEach((x, i) => {
      v += x * Math.cos((2 * Math.PI * d * (i - mid)) / m);
      sum += x;
    });
    return db20(v / sum);
  };
  for (const d of [0.1, 0.5, 0.9, 1.3]) near(chan.makeResponse(16, 8)(d), direct(16, 8, d), 1e-6, `recurrence against a direct sum at ${d}`);
  near(direct(256, 4, 0.5), direct(64, 4, 0.5), 0.01, '64 channels are enough for the shape');
  near(direct(256, 8, 1.2), direct(64, 8, 1.2), 0.5, 'also in the side lobes');
  const c = chan.toneInChannels({channels: 64, taps: 8, tone: 0.5, rate: 2457.6});
  near(c[4].db, c[5].db, 1e-9, 'a tone on the edge is equal in both channels');
  same([{taps: 1, tone: 0}, {taps: 8, tone: 0}, {taps: 8, tone: 0.5}].map((x) => chan.judgeChannelizer({channels: 64, rate: 2457.6, ...x}).verdict), ['suspicious', 'right', 'right'], 'channelizer verdicts');
}

// ---------- FFT floor
{
  const s = {n: 4096, averages: 16, bits: 12, rate: 4915.2};
  const f = floor.floorNumbers(s);
  near(f.floor, -74.01 - 33.11 + 1.76, 0.02, 'floor of an ideal 12-bit ADC, 4096 points, Hann');
  near(f.nsd, -74.01 - 93.9, 0.02, 'its noise density');
  near(f.bin, 1200, 1e-6, 'bin width 1.2 MHz');
  near(floor.spread(1), 5.57, 0.005, 'one FFT scatters by 5.6 dB');
  near(floor.spread(16), 1.10292, 1e-4, '16 averages');
  near(floor.spread(100), 0.43538, 1e-4, '100 averages');
  near(floor.scatterRange(1)[0], -12.899, 0.002, '5 % point of one FFT');
  near(floor.scatterRange(1)[1], 4.765, 0.002, '95 % point of one FFT');
  near(floor.scatterRange(16)[1], 1.5944, 0.001, '95 % point of 16 averages');
  near(floor.scatterRange(100)[0], -0.75, 0.001, '5 % point of 100 averages');
  near(floor.scatterRange(100)[1], 0.68175, 0.001, '95 % point of 100 averages');
  for (const averages of [1, 4, 64]) {
    const x = floor.floorNumbers({...s, averages});
    const y = floor.floorSpectrum({...s, averages}, 2048).y.filter((v) => v < -60);
    const mean = 10 * Math.log10(y.reduce((t, v) => t + 10 ** (v / 10), 0) / y.length);
    near(mean, x.floor, 0.35, `${averages} averages: mean of the drawn bins`);
    const inside = y.filter((v) => v > x.floor + x.range[0] && v < x.floor + x.range[1]).length / y.length;
    near(inside, 0.9, 0.03, `${averages} averages: share of bins inside the 90 % range`);
  }
  const at = (d) => floor.judgeFloorReading(s, f.floor + d).verdict;
  same([0, -2.5, 3, -6, 33.1, -10, 9, 25, 45].map(at), ['right', 'suspicious', 'suspicious', 'suspicious', 'wrong', 'wrong', 'suspicious', 'suspicious', 'wrong'], 'floor reading verdicts');
}

// ---------- every sentence, over a wide sweep of settings
{
  const pick = (u, list) => list[Math.floor(u() * list.length)];
  const between = (u, a, b) => a + u() * (b - a);
  const u = rng(99);
  const calls = [];
  const add = (name, c) => calls.push([name, c]);
  for (let i = 0; i < 1500; i++) {
    add('alias', alias.judgeAlias({fs: between(u, 500, 5000), tone: between(u, 1, 6000), nco: between(u, -2500, 2500), decim: pick(u, alias.DECIMATIONS)}));
    add('window', win.judgeWindow({win: pick(u, ['rect', 'hann', 'bh4']), offset: pick(u, [0, between(u, 0, 1)]), spacing: between(u, 1, 40), level2: between(u, -110, 0)}));
    add('cic', cic.judgeCic({r: Math.floor(between(u, 2, 129)), n: Math.floor(between(u, 1, 7)), m: pick(u, [1, 2]), band: between(u, 0.05, 0.5)}));
    const j = {jitter: between(u, 10, 5000), fin: between(u, 10, 6000), enob: between(u, 6, 14)};
    add('jitter', jitter.judgeJitter(j));
    add('reading', jitter.judgeReading(j, between(u, 10, 100)));
    const stage = () => ({name: pick(u, ['LNA', 'Filter']), gain: between(u, -30, 30), nf: between(u, 0, 30), iip3: between(u, -20, 60)});
    add('chain', cascade.judgeChain({stages: Array.from({length: Math.floor(u() * 6)}, stage), input: between(u, -120, 10), bw: 10 ** between(u, -3, 3), adcNsd: between(u, -160, -140)}));
    add('slack', timing.judgeSlack({period: between(u, 1, 10), tcq: between(u, 0.03, 0.3), levels: Math.floor(u() * 16), lut: between(u, 0.03, 0.3), net: between(u, 0.05, 1.5), setup: between(u, 0, 0.3), skew: between(u, -0.5, 0.5), uncertainty: between(u, 0, 0.3)}));
    add('mtbf', timing.judgeMtbf({fclk: between(u, 10, 800), fdata: 10 ** between(u, -3, 2.5), tau: between(u, 10, 300), t0: between(u, 10, 1000), stages: Math.floor(between(u, 1, 6)), lost: between(u, 0.1, 2)}));
    add('throughput', rate.judgeThroughput({rate: between(u, 100, 5000), bits: pick(u, [8, 12, 16]), iq: u() < 0.5, decim: pick(u, alias.DECIMATIONS), channels: Math.floor(between(u, 1, 17)), clock: between(u, 50, 600), width: pick(u, [32, 64, 128, 256, 512, 1024]), path: pick(u, ['stream', 'pl', 'ps', 'eth'])}));
    const fl = {n: 2 ** Math.floor(between(u, 6, 17)), averages: pick(u, [1, 2, 4, 16, 256, 1024]), bits: between(u, 6, 16), rate: between(u, 50, 5000)};
    add('floor', floor.judgeFloor(fl));
    add('floor reading', floor.judgeFloorReading(fl, between(u, -180, 0)));
    const pattern = Array.from({length: 8}, () => (u() < 0.6 ? 1 : 0));
    add('axis', axis.judgeAxis(axis.runAxis(pattern, pick(u, ['steady', 'gaps', 'free', 'drops']), Math.floor(u() * 30)).cycles));
    if (i % 10 === 0) {
      add('quantize', quant.judgeQuantize({bits: Math.floor(between(u, 2, 17)), level: between(u, -100, 6), rounding: pick(u, ['nearest', 'floor', 'zero'])}));
      add('fir', fir.judgeFir({taps: Math.floor(between(u, 5, 257)), cutoff: between(u, 0.01, 0.49), bits: Math.floor(between(u, 4, 19))}));
      add('fifo', fifo.judgeFifo({write: between(u, 10, 600), read: between(u, 10, 600), burst: Math.floor(between(u, 16, 4096)), gap: Math.floor(between(u, 0, 8192)), depth: 2 ** Math.floor(between(u, 4, 14))}));
      add('channelizer', chan.judgeChannelizer({channels: 64, taps: Math.floor(between(u, 1, 17)), tone: between(u, 0, 1), rate: 2457.6}));
    }
  }
  const seen = {};
  let longest = ['', ''];
  for (const [name, c] of calls) {
    (seen[name] ??= new Set()).add(c.verdict);
    if (c.why.length > longest[1].length) longest = [name, c.why];
    if (/NaN|undefined|Infinity|∞|null|[\u2013\u2014]/.test(c.why)) ok(false, `${name}: bad text: ${c.why}`);
  }
  ok(longest[1].length <= 240, `every sentence stays short; longest is ${longest[1].length} in ${longest[0]}: ${longest[1]}`);
  for (const [name, set] of Object.entries(seen)) ok(set.size >= 2, `${name}: the sweep reached only ${[...set]}`);
  checks += calls.length;
}

if (failures.length) {
  console.error(failures.slice(0, 40).map((f) => `FAIL ${f}`).join('\n'));
  console.error(`${failures.length} of ${checks} checks failed`);
  process.exit(1);
}
console.log(`explorers OK: ${checks} checks`);
