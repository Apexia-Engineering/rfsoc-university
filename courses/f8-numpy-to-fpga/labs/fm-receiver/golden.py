# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The FM receiver in integers: every line here is something the hardware does.

    python3 golden.py            run 40 ms, measure the audio, compare with floating point
    python3 golden.py --tables   write the ROM contents in tables/
    python3 golden.py --listen   write build/listen.wav, three seconds of a short tune

Chain: 1.92 MSPS I/Q -> mix the station to 0 Hz -> low-pass, keep 1 in 8 (240 kSPS)
-> phase of each sample -> phase difference = frequency -> low-pass, keep 1 in 5
(48 kSPS) -> de-emphasis -> 16-bit audio.
"""
from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

import scene

HERE = Path(__file__).resolve().parent
FS, FS_IF, FS_AUDIO = scene.FS, 240_000, 48_000
R_CHAN, R_AUDIO = 8, 5
N_CHAN, N_AUDIO = 128, 256
SINE_BITS = 10                                   # address bits of the sine table: 1024 entries
ITERATIONS, GUARD = 16, 4                        # CORDIC steps, and extra low bits inside it
PHASE_INC = round(-scene.STATION_HZ / FS * 2**32) % 2**32
ALPHA = round((1 - np.exp(-1 / (FS_AUDIO * scene.TAU))) * 2**16)
DEEMPH_FRAC = 8                                  # extra low bits kept in the de-emphasis register


# ------------------------------------------------------------------ small pieces
def wrap(v: np.ndarray, bits: int) -> np.ndarray:
    """What a register of this many bits keeps."""
    return ((v + (1 << (bits - 1))) & ((1 << bits) - 1)) - (1 << (bits - 1))


def round_shift(v: np.ndarray, shift: int) -> np.ndarray:
    return (v + (1 << (shift - 1))) >> shift


def saturate(v: np.ndarray, bits: int = 16) -> np.ndarray:
    return np.clip(v, -(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def lowpass(n: int, cutoff: float, fs: float, beta: float) -> np.ndarray:
    """Windowed sinc with a Kaiser window and a gain of 1 at 0 Hz."""
    k = np.arange(n) - (n - 1) / 2
    h = np.sinc(2 * cutoff / fs * k) * np.kaiser(n, beta)
    return h / h.sum()


def quantize_taps(h: np.ndarray) -> tuple[np.ndarray, int]:
    """16-bit taps with as many fractional bits as the largest one allows."""
    frac = 15
    while np.abs(h).max() * 2.0 ** (frac + 1) < 2**15 - 1:
        frac += 1
    return np.floor(h * 2.0**frac + 0.5).astype(np.int64), frac


H_CHAN, CHAN_SHIFT = quantize_taps(lowpass(N_CHAN, 118e3, FS, 5.65))
H_AUDIO, AUDIO_SHIFT = quantize_taps(lowpass(N_AUDIO, 17e3, FS_IF, 6.2))
SINE = np.floor(32767 * np.sin(2 * np.pi * np.arange(1 << SINE_BITS) / (1 << SINE_BITS)) + 0.5).astype(np.int64)
ATAN = [round(np.arctan(2.0**-i) / (2 * np.pi) * 2 ** (16 + GUARD)) for i in range(ITERATIONS)]  # in turns


# ------------------------------------------------------------------ the blocks
def mixer(i: np.ndarray, q: np.ndarray, inc: int = PHASE_INC) -> tuple[np.ndarray, np.ndarray]:
    """Multiply by exp(j 2 pi phase). The phase register is 32 bits and wraps on purpose."""
    phase = (np.arange(len(i), dtype=np.uint64) * np.uint64(inc)) % np.uint64(2**32)
    addr = (phase >> np.uint64(32 - SINE_BITS)).astype(np.int64)
    s = SINE[addr]
    c = SINE[(addr + (1 << (SINE_BITS - 2))) % (1 << SINE_BITS)]   # cosine: a quarter turn ahead
    return saturate(round_shift(i * c - q * s, 15)), saturate(round_shift(i * s + q * c, 15))


def fir_decim(x: np.ndarray, h: np.ndarray, r: int, shift: int) -> np.ndarray:
    """Filter, then keep every r-th output: the ones that follow inputs r-1, 2r-1, ..."""
    return saturate(round_shift(np.convolve(x, h)[: len(x)][r - 1 :: r], shift))


def cordic_phase(i: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Angle of i + jq as a 16-bit fraction of a turn: 2**15 is half a turn."""
    flip = i < 0                                           # first turn by 180 degrees into the right half
    x = np.where(flip, -i, i) << GUARD
    y = np.where(flip, -q, q) << GUARD
    a = np.where(flip, 1 << (15 + GUARD), 0)
    for k in range(ITERATIONS):                            # rotate towards y = 0, adding up the angle
        up = y >= 0
        dx, dy = y >> k, x >> k
        x, y = np.where(up, x + dx, x - dx), np.where(up, y - dy, y + dy)
        a = a + np.where(up, ATAN[k], -ATAN[k])
    return wrap(round_shift(a, GUARD), 16)


def discriminator(i: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Phase now minus phase one sample ago, in 16 bits. The wrap is what makes it right."""
    p = cordic_phase(i, q)
    return wrap(p - np.concatenate([[0], p[:-1]]), 16)


def deemphasis(x: np.ndarray, alpha: int = ALPHA) -> np.ndarray:
    """One-pole low-pass: move a fraction alpha of the way to the input on every sample."""
    s, out = 0, []
    for v in x.tolist():
        s += (((v << DEEMPH_FRAC) - s) * alpha + (1 << 15)) >> 16
        out.append((s + (1 << (DEEMPH_FRAC - 1))) >> DEEMPH_FRAC)
    return saturate(np.array(out, dtype=np.int64))


def receive(i: np.ndarray, q: np.ndarray) -> dict[str, np.ndarray]:
    """The whole chain. Every stage is returned, so every block can be checked on its own."""
    mi, mq = mixer(i, q)
    ci, cq = fir_decim(mi, H_CHAN, R_CHAN, CHAN_SHIFT), fir_decim(mq, H_CHAN, R_CHAN, CHAN_SHIFT)
    disc = discriminator(ci, cq)
    wide = fir_decim(disc, H_AUDIO, R_AUDIO, AUDIO_SHIFT)
    return {"i": i, "q": q, "mix_i": mi, "mix_q": mq, "chan_i": ci, "chan_q": cq, "disc": disc, "wide": wide, "audio": deemphasis(wide)}


def receive_float(i: np.ndarray, q: np.ndarray) -> np.ndarray:
    """The same receiver in double precision, for comparison. Same filters, no rounding."""
    n = np.arange(len(i))
    z = (i + 1j * q) * np.exp(-2j * np.pi * scene.STATION_HZ / FS * n)
    z = np.convolve(z, lowpass(N_CHAN, 118e3, FS, 5.65))[: len(z)][R_CHAN - 1 :: R_CHAN]
    d = np.angle(z * np.conj(np.concatenate([[1], z[:-1]]))) / (2 * np.pi) * 2**16
    w = np.convolve(d, lowpass(N_AUDIO, 17e3, FS_IF, 6.2))[: len(d)][R_AUDIO - 1 :: R_AUDIO]
    a, s, out = 1 - np.exp(-1 / (FS_AUDIO * scene.TAU)), 0.0, []
    for v in w:
        s += a * (v - s)
        out.append(s)
    return np.array(out)


# ------------------------------------------------------------------ measuring
def fit(audio: np.ndarray, tones: list[float], skip: int = 480) -> tuple[list[float], float]:
    """Least-squares fit of known tones. Returns their amplitudes and the level of everything else."""
    y = audio[skip:].astype(float)
    t = np.arange(skip, skip + len(y)) / FS_AUDIO
    cols = [np.ones_like(t)] + [f(2 * np.pi * hz * t) for hz in tones for f in (np.sin, np.cos)]
    A = np.stack(cols, axis=1)
    c = np.linalg.lstsq(A, y, rcond=None)[0]
    rest = y - A @ c
    return [float(np.hypot(c[1 + 2 * k], c[2 + 2 * k])) for k in range(len(tones))], float(np.sqrt(np.mean(rest**2)))


def write_tables() -> None:
    folder = HERE / "tables"
    folder.mkdir(exist_ok=True)
    for name, table in (("sine", SINE), ("chan", H_CHAN), ("audio", H_AUDIO)):
        (folder / f"{name}.hex").write_text("".join(f"{int(v) & 0xFFFF:04x}\n" for v in table), encoding="utf-8")


def listen(path: Path) -> None:
    """A rising scale through the whole receiver, block by block, as a WAV file."""
    notes, audio = [392.0, 440.0, 493.9, 523.3, 587.3, 659.3, 740.0, 784.0], []
    for k, hz in enumerate(notes * 2):
        i, q = scene.make(0.19, seed=k, left=[(hz, 0.5)], right=[(hz * 1.5, 0.2)])
        audio.append(receive(i, q)["audio"])
    data = np.concatenate(audio).astype("<i2")
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS_AUDIO)
        w.writeframes(data.tobytes())
    print(f"wrote build/{path.name}: {len(data) / FS_AUDIO:.1f} s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--listen", action="store_true")
    args = ap.parse_args()
    if args.tables:
        write_tables()
        return
    if args.listen:
        listen(HERE / "build" / "listen.wav")
        return
    i, q = scene.make(0.04)
    out = receive(i, q)
    ref = receive_float(i, q)
    print(f"{len(i)} I/Q samples in, {len(out['audio'])} audio samples out")
    for name in ("i", "mix_i", "chan_i", "disc", "wide", "audio"):
        v = out[name][len(out[name]) // 4 :]
        print(f"  {name:7} {FS if name in ('i', 'mix_i') else FS_IF if name in ('chan_i', 'disc') else FS_AUDIO:8d} SPS   largest {np.abs(v).max():6d}   rms {np.sqrt(np.mean(v.astype(float) ** 2)):8.1f}")
    (a1, a2), rest = fit(out["audio"], [1000.0, 2500.0])
    (f1, f2), frest = fit(ref, [1000.0, 2500.0])
    print(f"1000 Hz at {a1:.0f}, 2500 Hz at {a2:.0f}, everything else {rest:.2f} rms: {20 * np.log10(np.hypot(a1, a2) / 2**0.5 / rest):.1f} dB")
    print(f"in floating point: {f1:.0f}, {f2:.0f} and {frest:.2f} rms")
    err = out["audio"][480:] - ref[480:]
    print(f"integers minus floating point: mean {err.mean():.3f}, rms {err.std():.3f}, largest {np.abs(err).max():.2f} LSB")


if __name__ == "__main__":
    main()
