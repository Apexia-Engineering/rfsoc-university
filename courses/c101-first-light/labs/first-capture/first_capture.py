#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""First capture, as in 101 module 6: put a frequency axis and a level in dBFS on what
transfer() returns, and move the RF-ADC's NCO.

    python3 first_capture.py --simulate                    a simulated 1000 MHz tone
    python3 first_capture.py --simulate --rf 1500 --nco 1600
    python3 first_capture.py --simulate --n 32768 --lose 8 the same with eight samples missing
    python3 first_capture.py --board --tx 1 --rx 3         the board (PYNQ image, as root)

Frequencies in MHz. Needs NumPy.
"""
from __future__ import annotations

import argparse

import numpy as np

FS_OUT = 2457.6       # complex sample rate transfer() returns, MSPS (4915.2 decimated by 2)
NCO = 1228.8          # the base overlay's RF-ADC NCO: the RF frequency at the centre of a capture
N = 4096
EVENT_MIXER = 1       # xrfdc.EVENT_MIXER
BEAT = 8              # samples the fabric moves per clock: the base overlay loses whole beats or none
STEADY_DEG = 5.0      # a tone that leaves its own track by more than this has samples missing


def blackman_harris(n: int) -> np.ndarray:
    a0, a1, a2, a3 = 0.35875, 0.48829, 0.14128, 0.01168
    x = 2 * np.pi * np.arange(n) / n
    return a0 - a1 * np.cos(x) + a2 * np.cos(2 * x) - a3 * np.cos(3 * x)


def freq_axis(n: int, fs: float = FS_OUT, nco: float = NCO) -> np.ndarray:
    """RF frequency of each bin, after fftshift: the NCO plus the bin's offset."""
    return nco + np.fft.fftshift(np.fft.fftfreq(n, d=1 / fs))


def spectrum_dbfs(x: np.ndarray) -> np.ndarray:
    """Level of each bin, fftshifted, in dBFS: a complex tone of amplitude 1.0 on a bin reads 0."""
    x = np.asarray(x, dtype=complex)
    w = blackman_harris(len(x))
    spec = np.fft.fftshift(np.fft.fft(x * w)) / np.sum(w)
    return 20 * np.log10(np.maximum(np.abs(spec), 1e-15))


def peak(x: np.ndarray, fs: float = FS_OUT, nco: float = NCO, guard: int = 8) -> tuple[float, float, float]:
    """(frequency of the strongest bin, its level, the noise floor per bin), MHz and dBFS.

    The floor is the mean power of every bin more than `guard` bins from the peak."""
    level = spectrum_dbfs(x)
    k = int(np.argmax(level))
    far = np.abs(np.arange(len(level)) - k) > guard
    floor = 10 * np.log10(np.mean(10 ** (level[far] / 10)))
    return float(freq_axis(len(x), fs, nco)[k]), float(level[k]), float(floor)


def simulate(rf: float, amp: float = 0.25, n: int = N, nco: float = NCO, noise_dbfs: float = -60.0,
             fs: float = FS_OUT, seed: int = 1) -> np.ndarray:
    """What transfer() would return for a tone at `rf`: a complex tone at rf - nco, white noise
    with `noise_dbfs` of total power, rounded to 16-bit words and scaled by 2**-15."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fs
    sigma = np.sqrt(10 ** (noise_dbfs / 10) / 2)
    x = amp * np.exp(2j * np.pi * (rf - nco) * t)
    x += sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    q = lambda v: np.clip(np.round(v * 2**15), -2**15, 2**15 - 1) * 2**-15
    return q(x.real) + 1j * q(x.imag)


def steadiness(x: np.ndarray, rf: float, nco: float = NCO, fs: float = FS_OUT,
               block: int = 32) -> tuple[float, int | None]:
    """Does a tone at exactly `rf` turn at one steady rate from the first sample to the last?

    Takes the tone's own rotation away, averages every `block` samples and compares each average
    with the start of the capture. Returns (largest difference in degrees, first sample where it
    passes STEADY_DEG, or None). Lost samples shift everything behind them, so the tone jumps."""
    x = np.asarray(x, dtype=complex)
    block = min(block, len(x))
    n = len(x) // block * block
    still = x[:n] * np.exp(-2j * np.pi * (rf - nco) / fs * np.arange(n))
    means = still.reshape(-1, block).mean(axis=1)
    start = means[:max(1, len(means) // 16)].mean()
    away = np.abs(means / start - 1)                    # also catches I and Q slipping apart
    deg = np.degrees(2 * np.arcsin(np.minimum(away / 2, 1)))
    bad = np.flatnonzero(deg > STEADY_DEG)
    return float(deg.max()), int(bad[0]) * block if len(bad) else None


def steady_report(x: np.ndarray, rf: float, nco: float = NCO) -> str:
    deg, where = steadiness(x, rf, nco)
    if where is None:
        return f"tone steady to {deg:.1f} degrees from the first sample to the last: none lost"
    return f"tone leaves its track by up to {deg:.0f} degrees, from about sample {where}: samples were lost"


def missing_bytes(channel, n: int) -> int:
    """Bytes the channel's two DMAs did not receive in the last transfer(n). transfer() never looks.
    I and Q are 16-bit words, and transfer() asks for whole beats of eight samples."""
    want = 2 * BEAT * -(-n // BEAT)
    got = [dma.recvchannel.transferred for dma in (channel.axi_dma_real, channel.axi_dma_imag)]
    return sum(want - g for g in got)


def set_adc_nco(block, freq: float, event: int = EVENT_MIXER) -> None:
    """Centre an RF-ADC block's captures on `freq` MHz. The base overlay mixes the ADC down with a
    negative frequency and applies mixer changes on a tile event, so UpdateEvent is needed."""
    block.MixerSettings["Freq"] = -freq
    block.UpdateEvent(event)


def capture_board(tx: int, rx: int, rf: float, nco: float, gain: float, n: int) -> np.ndarray:
    from pynq.overlays.base import BaseOverlay

    base = BaseOverlay("base.bit")
    base.init_rf_clks()
    tx_ch = base.radio.transmitter.channel
    rx_ch = base.radio.receiver.channel
    try:
        for ch in tx_ch:
            ch.control.enable = False
        tx_ch[tx].dac_block.MixerSettings["Freq"] = rf
        tx_ch[tx].control.gain = gain
        tx_ch[tx].control.enable = True
        set_adc_nco(rx_ch[rx].adc_block, nco)
        rx_ch[rx].transfer(n)         # one throwaway capture so the new settings have settled
        x = rx_ch[rx].transfer(n)
        short = missing_bytes(rx_ch[rx], n)
        if short:
            print(f"warning: the DMAs received {short} bytes too few, so the end of this capture is not real")
        return x
    finally:
        for ch in tx_ch:
            ch.control.enable = False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--simulate", action="store_true")
    mode.add_argument("--board", action="store_true")
    ap.add_argument("--rf", type=float, default=1000.0, help="tone frequency, MHz (default 1000)")
    ap.add_argument("--nco", type=float, default=NCO, help="RF-ADC NCO, MHz (default 1228.8)")
    ap.add_argument("--n", type=int, default=N, help="samples, 16 to 32768 (default 4096)")
    ap.add_argument("--tx", type=int, default=1, help="transmitter channel, board only (default 1, DAC_A)")
    ap.add_argument("--rx", type=int, default=3, help="receiver channel, board only (default 3, ADC_A)")
    ap.add_argument("--gain", type=float, default=0.5, help="amplitude controller, board only")
    ap.add_argument("--lose", type=int, default=0, metavar="K",
                    help="simulation only: drop K samples three quarters of the way through")
    args = ap.parse_args(argv)
    if not 16 <= args.n <= 32768:
        ap.error("transfer() accepts 16 to 32768 samples")
    if args.board:
        x = capture_board(args.tx, args.rx, args.rf, args.nco, args.gain, args.n)
    else:
        x = simulate(args.rf, n=args.n + args.lose, nco=args.nco)
        x = np.delete(x, slice(3 * args.n // 4, 3 * args.n // 4 + args.lose))
    f, level, floor = peak(x, nco=args.nco)
    print(f"{args.n} samples, {FS_OUT / args.n * 1000:.1f} kHz bins, centred on {args.nco:.1f} MHz: "
          f"peak at {f:.1f} MHz, {level:.1f} dBFS; floor {floor:.1f} dBFS per bin")
    if args.board or args.lose:
        print(steady_report(x, args.rf, args.nco))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
