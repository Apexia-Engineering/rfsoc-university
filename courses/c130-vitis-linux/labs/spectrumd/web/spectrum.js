// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The spectrum block of server/protocol.py, in JavaScript. No libraries. The page imports this
// file, and so does the test, which compares it with the Python golden model.

export const FULL_SCALE_DB = 10 * Math.log10(2 ** 58); // a Q48.16 word of 2^58 is 0 dBFS

export function decode(buffer) {
  const v = new DataView(buffer);
  if (v.getUint32(0, true) !== 0x31435053 || v.getUint16(6, true) !== 1) throw new Error('not a spectrum block of version 1');
  const size = v.getUint16(4, true), n = v.getUint32(12, true);
  const fs = v.getFloat64(32, true), nco = v.getFloat64(40, true);
  const mhz = new Float64Array(n), dbfs = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const bin = (i + n / 2) % n;                       // lowest frequency first: bins above n/2 are below the NCO
    const at = size + 8 * bin;
    const p = v.getUint32(at + 4, true) * 4294967296 + v.getUint32(at, true);
    mhz[i] = (nco + (i - n / 2) * fs / n) / 1e6;
    dbfs[i] = p > 0 ? 10 * Math.log10(p) - FULL_SCALE_DB : -Infinity;
  }
  let peak = 0;
  for (let i = 1; i < n; i++) if (dbfs[i] > dbfs[peak]) peak = i;
  return {
    seq: v.getUint32(8, true), avgLog2: v.getUint32(16, true), status: v.getUint32(20, true),
    simulated: (v.getUint32(48, true) & 1) === 1, settings: v.getUint32(52, true),
    fs, nco, mhz, dbfs, peak,
  };
}

// 4096 bins on a canvas of fewer pixels: keep the largest of each column, or a narrow line vanishes.
export function columns(dbfs, width) {
  const out = new Float64Array(width).fill(-Infinity);
  for (let i = 0; i < dbfs.length; i++) {
    const x = Math.min(width - 1, Math.floor(i * width / dbfs.length));
    if (dbfs[i] > out[x]) out[x] = dbfs[i];
  }
  return out;
}
