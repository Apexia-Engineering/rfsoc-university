#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: a bit-true model of the streaming FFT, and the noise it adds.

    python3 fft_model.py            noise against FFT length, from the model
    python3 fft_model.py --write    write rtl/fft_pkg.vhd and rtl/fft_pkg.sv

For the noise floor of a real signal, see floor.py.

Radix-2, decimation in frequency. Every stage halves the data with convergent
rounding, so the whole transform computes X[k] / N and the sums cannot overflow.
Outputs come in bit-reversed order, as they do in the hardware.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402

HERE = Path(__file__).resolve().parent
W = 16           # data, real and imaginary
TW_FRAC = 16     # twiddles are 18 bits with 16 after the point, so that +1 is exact
N_MAX = 64       # longest transform the stored twiddles cover


def twiddle(size: int) -> tuple[np.ndarray, np.ndarray]:
    """exp(-2j pi k / size) for the first half turn, as 18-bit integers."""
    a = 2 * np.pi * np.arange(size // 2) / size
    return np.rint(np.cos(a) * 2**TW_FRAC).astype(np.int64), np.rint(-np.sin(a) * 2**TW_FRAC).astype(np.int64)


def bit_reverse(n: int) -> np.ndarray:
    """Bin number of each output, in the order the hardware sends them."""
    bits = n.bit_length() - 1
    return np.array([int(format(i, f"0{bits}b")[::-1], 2) for i in range(n)])


def fft_fixed(re, im, w: int = W, halving: str = "half_even", product: str = "half_even") -> tuple[np.ndarray, np.ndarray]:
    """Frames of N samples in the last axis; returns X / N in bit-reversed order.

    The RTL rounds to even everywhere. `halving` and `product` choose another mode for
    the divisions by two and for the twiddle products, to see what it would cost.
    """
    re, im = np.array(re, dtype=np.int64), np.array(im, dtype=np.int64)
    n = re.shape[-1]
    shape = re.shape
    d = n // 2
    while d >= 1:
        re, im = re.reshape(-1, 2, d), im.reshape(-1, 2, d)
        sums, difs = [], []
        for v in (re, im):
            sums.append(fx.rshift(v[:, 0] + v[:, 1], 1, halving))
            difs.append(fx.saturate(fx.rshift(v[:, 0] - v[:, 1], 1, halving), w))  # max - min rounds up to one too many
        c, s = twiddle(2 * d)
        tre = fx.saturate(fx.rshift(difs[0] * c - difs[1] * s, TW_FRAC, product), w)
        tim = fx.saturate(fx.rshift(difs[0] * s + difs[1] * c, TW_FRAC, product), w)
        re = np.stack([sums[0], tre], axis=1).reshape(shape)
        im = np.stack([sums[1], tim], axis=1).reshape(shape)
        d //= 2
    return re, im


def snr_db(n: int, frames: int = 64, level: float = 0.25, w: int = W, seed: int = 1) -> float:
    """Error of the fixed-point FFT against np.fft, for noise with the given RMS per component."""
    rng = np.random.default_rng(seed)
    full = 2 ** (w - 1)
    x = [fx.saturate(np.rint(rng.normal(0, level * full, (frames, n))).astype(np.int64), w) for _ in range(2)]
    re, im = fft_fixed(*x, w=w)
    want = np.fft.fft(x[0] + 1j * x[1], axis=-1)[:, bit_reverse(n)] / n
    return fx.sqnr_db(want, re + 1j * im)


def noise_lsb2(n: int, w: int = W, frames: int = 200, seed: int = 2) -> float:
    """Mean squared error per output bin, real plus imaginary, in output LSB squared."""
    rng = np.random.default_rng(seed)
    full = 2 ** (w - 1)
    x = [fx.saturate(np.rint(rng.normal(0, 0.25 * full, (frames, n))).astype(np.int64), w) for _ in range(2)]
    re, im = fft_fixed(*x, w=w)
    want = np.fft.fft(x[0] + 1j * x[1], axis=-1)[:, bit_reverse(n)] / n
    return float(np.mean(np.abs(re + 1j * im - want) ** 2))


def verilog() -> str:
    c, s = twiddle(N_MAX)
    word = lambda v: f"18'h{int(v) & 0x3FFFF:05X}"  # noqa: E731
    rows = lambda t: (",\n    ").join(", ".join(word(v) for v in t[::-1][i : i + 8]) for i in range(0, len(t), 8))  # noqa: E731
    return f"""// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fft_pkg: written by fft_model.py. exp(-2j*pi*k/{N_MAX}) for k = 0 to {N_MAX // 2 - 1}, 18-bit signed with 16
// fraction bits. Entry k is TW_RE[18*k +: 18]; a shorter block uses every 2nd, 4th ... entry.
package fft_pkg;
  localparam int TW_N = {N_MAX // 2};
  localparam logic [18*TW_N-1:0] TW_RE = {{
    {rows(c)}
  }};
  localparam logic [18*TW_N-1:0] TW_IM = {{
    {rows(s)}
  }};
endpackage
"""


def vhdl() -> str:
    c, s = twiddle(N_MAX)
    rows = lambda t: (",\n    ").join(str(int(v)) for v in t)  # noqa: E731
    return f"""-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fft_pkg: written by fft_model.py. exp(-2j*pi*k/{N_MAX}) for k = 0 to {N_MAX // 2 - 1}, 18-bit signed with 16
-- fraction bits. A shorter block uses every 2nd, 4th ... entry.

package fft_pkg is

  constant TW_N : positive := {N_MAX // 2};

  type int_array is array(natural range <>) of integer;

  constant TW_RE : int_array(0 to TW_N - 1) :=
  (
    {rows(c)}
  );

  constant TW_IM : int_array(0 to TW_N - 1) :=
  (
    {rows(s)}
  );

end package fft_pkg;
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    if ap.parse_args().write:
        (HERE / "rtl/fft_pkg.sv").write_text(verilog())
        (HERE / "rtl/fft_pkg.vhd").write_text(vhdl())
        print("wrote rtl/fft_pkg.sv and rtl/fft_pkg.vhd")
        return
    print("    N   SNR 16-bit   SNR 18-bit   noise per bin (16-bit, LSB squared)")
    for n in (16, 64, 256, 1024, 4096):
        print(f"{n:5d}  {snr_db(n):8.1f} dB  {snr_db(n, w=18):8.1f} dB  {noise_lsb2(n, frames=max(4, 20000 // n)):8.3f}")


if __name__ == "__main__":
    main()
