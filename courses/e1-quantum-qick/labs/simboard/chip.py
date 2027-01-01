# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A cable, or a fridge with one qubit in it, for programs that expect an RFSoC board.

Everything here is NumPy. Times are in microseconds, frequencies in MHz, amplitudes are fractions of full scale.

The model, and what it leaves out:

* The qubit is a two-level system: a Bloch vector that turns under the drive and decays with T1 and T2.
  Real chips have a third level, which a short strong pulse also reaches. This one has not.
* The readout is a resonator whose frequency depends on the state of the qubit. A tone near resonance comes back
  with one amplitude and phase for "ground" and another for "excited".
* A measurement gives one answer per shot, 0 or 1, and leaves the qubit in that state. Noise is added afterwards.
* The ADC clips at full scale.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import expm
from scipy.signal import lfilter

ADC_FULL_SCALE = 8192.0   # |I + jQ| that a full-scale sine reads, after two multipliers that each halve it
F_DECIMATED = 552.96      # MHz, the rate of the readout's I/Q samples on the RFSoC 4x2 firmware


@dataclass(frozen=True)
class Pulse:
    """One pulse from one generator. `env` holds complex amplitudes, each lasting `dt`."""
    ch: int
    t0: float
    freq: float
    env: np.ndarray
    dt: float
    phase: float = 0.0    # degrees

    @property
    def end(self) -> float:
        return self.t0 + self.dt * len(self.env)


@dataclass(frozen=True)
class Window:
    """One readout window: the ADC channel, when it opens, how many decimated samples, and the tuning frequency."""
    ro: int
    t0: float
    n: int
    freq: float
    phase: float = 0.0

    @property
    def length(self) -> float:
        return self.n / F_DECIMATED


@dataclass(frozen=True)
class Shot:
    """What the program does between two repetitions, and how long it is until the next one starts."""
    pulses: tuple[Pulse, ...]
    windows: tuple[Window, ...]
    period: float


@dataclass(frozen=True)
class Cable:
    """A cable from a generator to a readout. Nothing else."""
    delay: float = 0.35       # us, from the DAC's command to the ADC's samples
    loss_db: float = 6.0
    noise: float = 12.0       # rms of I and of Q in one decimated sample, in readout units

    def response(self, x: np.ndarray, _freq: float, _excited: bool) -> np.ndarray:
        return x * 10 ** (-self.loss_db / 20)


@dataclass(frozen=True)
class Qubit:
    """One transmon-like qubit and its readout resonator. The defaults are typical of published devices."""
    f_q: float = 4210.0       # MHz, the qubit
    f_r: float = 5905.0       # MHz, the resonator while the qubit is in its ground state
    chi2: float = -0.9        # MHz, how far the resonator moves when the qubit is excited
    kappa: float = 1.3        # MHz, the resonator's full width at half maximum
    t1: float = 62.0          # us
    t2: float = 48.0          # us
    p_th: float = 0.03        # probability of finding an idle qubit excited
    rabi: float = 50.0        # MHz, turns per us at a full-scale drive on resonance
    qubit_ch: int = 1         # generator wired to the qubit
    delay: float = 0.35
    loss_db: float = 31.0     # the sample sees little power, and the amplifiers do not make up for all of it
    noise: float = 150.0      # mostly the first amplifier's
    leak: float = 0.0         # fraction of the qubit drive that reaches the ADC directly

    def response(self, x: np.ndarray, freq: float, excited: bool) -> np.ndarray:
        """The resonator's output for the input `x`, sampled at F_DECIMATED, in the frame of the tone."""
        half = np.pi * self.kappa                                          # rad/us, half the energy decay rate
        pole = half + 2j * np.pi * (self.f_r + (self.chi2 if excited else 0.0) - freq)
        keep = np.exp(-pole / F_DECIMATED)
        return lfilter([(1 - keep) * half / pole], [1, -keep], x) * 10 ** (-self.loss_db / 20)

    def decay(self, p: float, t: float) -> float:
        """Probability of `excited` after `t` us of doing nothing."""
        return self.p_th + (p - self.p_th) * float(np.exp(-t / self.t1))


def clip_gain(a: np.ndarray) -> np.ndarray:
    """What remains of a carrier of amplitude `a` (1 is full scale) after an ADC that clips at 1.

    This is the amplitude of the fundamental only, which is what a narrow readout keeps. It tends to 4/pi.
    """
    a = np.abs(np.asarray(a, float))
    over = np.maximum(a, 1.0)
    fundamental = 2 / np.pi * (over * np.arcsin(1 / over) + np.sqrt(1 - 1 / over**2))
    return np.where(a <= 1, a, fundamental)


def bloch_map(q: Qubit, pulses: list[Pulse], t0: float, t1: float) -> np.ndarray:
    """4 x 4 matrix that takes (x, y, z, 1) from time t0 to t1, in the frame that turns at the qubit's frequency.

    z = +1 is the ground state, z = -1 the excited state.
    """
    def idle(dt: float) -> np.ndarray:
        e2, e1, z_eq = np.exp(-dt / q.t2), np.exp(-dt / q.t1), 1 - 2 * q.p_th
        return np.array([[e2, 0, 0, 0], [0, e2, 0, 0], [0, 0, e1, (1 - e1) * z_eq], [0, 0, 0, 1.0]])

    total, now = np.eye(4), t0
    for p in sorted(pulses, key=lambda p: p.t0):
        if p.t0 < now - 1e-9:
            raise ValueError("two qubit pulses overlap, which this model does not handle")
        total = idle(p.t0 - now) @ total
        delta = 2 * np.pi * (p.freq - q.f_q)                               # rad/us
        active = np.abs(p.env) > 0
        rate = 2 * np.pi * q.rabi * np.abs(p.env)
        angle = np.angle(p.env) + np.deg2rad(p.phase)
        gen = np.zeros((len(p.env), 4, 4))
        # In the frame of the drive the vector turns about (rate cos, rate sin, -delta), and relaxes.
        wx, wy, wz = rate * np.cos(angle), rate * np.sin(angle), np.full(len(p.env), -delta)
        gen[:, 0, 1], gen[:, 0, 2], gen[:, 1, 0] = -wz, wy, wz
        gen[:, 1, 2], gen[:, 2, 0], gen[:, 2, 1] = -wx, -wy, wx
        gen[:, 0, 0] = gen[:, 1, 1] = -1 / q.t2
        gen[:, 2, 2], gen[:, 2, 3] = -1 / q.t1, (1 - 2 * q.p_th) / q.t1
        steps = expm(gen * p.dt) if active.any() else np.stack([idle(p.dt)] * len(p.env))

        def turn(t: float) -> np.ndarray:
            c, s = np.cos(delta * t), np.sin(delta * t)
            return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])

        block = turn(-p.t0)
        for m in steps:
            block = m @ block
        total, now = turn(p.end) @ block @ total, p.end
    return idle(t1 - now) @ total


@dataclass
class Bench:
    """Plays shots on a cable or on a qubit and returns what the readout buffers would hold."""
    thing: Cable | Qubit
    wires: dict[int, tuple[int, ...]] = field(default_factory=lambda: {0: (0,)})   # readout -> generators it hears
    seed: int = 1
    clock: float = 0.0        # us since power-up: the DDSs never stop, and programs start when they start

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.seed)
        self._cache: dict[tuple, np.ndarray] = {}

    # ---- what the ADC sees -------------------------------------------------------------------------------------
    def _field(self, shot: Shot, w: Window, excited: bool) -> np.ndarray:
        """Noise-free I + jQ of every decimated sample in the window, in readout units."""
        pulses = [(p, 1.0) for p in shot.pulses if p.ch in self.wires.get(w.ro, ())]
        q = self.thing
        direct = [(p, q.leak) for p in shot.pulses if isinstance(q, Qubit) and q.leak and p.ch == q.qubit_ch]
        key = (w, excited, tuple((p.t0, p.freq, p.phase, p.dt, p.env.tobytes()) for p, _ in pulses + direct))
        if key in self._cache:
            return self._cache[key]
        start = min([w.t0] + [p.t0 + q.delay for p, _ in pulses])
        lead = int(round((w.t0 - start) * F_DECIMATED))
        t = w.t0 + (np.arange(-lead, w.n) + 0.5) / F_DECIMATED - q.delay    # when this sample left the DAC

        def sent(items: list[tuple[Pulse, float]]) -> np.ndarray:
            x = np.zeros(len(t), complex)
            for p, scale in items:
                k = np.floor((t - p.t0) / p.dt).astype(int)
                inside = (k >= 0) & (k < len(p.env))
                df = self.beat(p.freq, w.freq)
                x[inside] += scale * p.env[k[inside]] * np.exp(1j * (np.deg2rad(p.phase) + 2 * np.pi * df * t[inside]))
            return x

        freq = pulses[0][0].freq if pulses else w.freq
        y = q.response(sent(pulses), freq, excited)[lead:] + sent(direct)[lead:] * 10 ** (-q.loss_db / 20)
        size = np.abs(y)
        y = np.where(size > 1, y / np.maximum(size, 1e-12) * clip_gain(size), y)
        y = y * ADC_FULL_SCALE * np.exp(-1j * np.deg2rad(w.phase))
        if len(self._cache) > 4000:
            self._cache.clear()
        self._cache[key] = y
        return y

    @staticmethod
    def beat(f_gen: float, f_ro: float, fs_adc: float = 4423.68) -> float:
        """MHz between a tone and a readout's tuning, whatever Nyquist zone of the ADC the tone is in."""
        return (f_gen - f_ro + fs_adc / 2) % fs_adc - fs_adc / 2

    # ---- running -----------------------------------------------------------------------------------------------
    def run(self, shots: list[Shot], reps: int, reps_inner: bool = False, traces: bool = False) -> list[np.ndarray]:
        """Play the list `reps` times. One array per readout channel used, in order of first use.

        Without `traces`: shape (played, windows, 2), sums over the window, as the accumulated buffer holds.
        With `traces`: shape (played, windows, n, 2), every decimated sample.
        """
        ros = list(dict.fromkeys(w.ro for s in shots for w in s.windows))
        out: dict[int, list] = {ro: [] for ro in ros}
        order = [i for i in range(len(shots)) for _ in range(reps)] if reps_inner else list(range(len(shots))) * reps
        plans = [self._plan(s) for s in shots]
        seen = [[self._seen(s, w, traces) for w in s.windows] for s in shots]
        p = self.thing.p_th if isinstance(self.thing, Qubit) else 0.0
        for i in order:
            shot, per_ro = shots[i], {ro: [] for ro in ros}
            tail = shot.period
            for (a, b), w, view in zip(plans[i], shot.windows, seen[i], strict=False):
                split, excited = w.n, False
                if isinstance(self.thing, Qubit):
                    excited = bool(self.rng.random() < a + b * p)
                    rate = ((1 - self.thing.p_th) if excited else self.thing.p_th) / self.thing.t1
                    jump = self.rng.exponential(1 / rate) if rate > 0 else np.inf
                    split = int(min(w.n, jump * F_DECIMATED))
                    p = float(excited if split >= w.n else not excited)
                per_ro[w.ro].append(self._read(view, w, excited, split, traces))
                tail = shot.period - (w.t0 + w.length)
            if isinstance(self.thing, Qubit):
                p = self.thing.decay(p, max(tail, 0.0)) if shot.windows else self._end(plans[i], p)
            for ro in ros:
                out[ro].append(per_ro[ro])
            self.clock += shot.period
        self.clock += float(self.rng.uniform(1e5, 1e6))                     # Python is slow between two runs
        return [np.array(out[ro]) for ro in ros]

    def _plan(self, shot: Shot) -> list[tuple[float, float]]:
        """For each window (a, b): P(excited when it opens) = a + b * P(excited at the start of its stretch)."""
        if not isinstance(self.thing, Qubit):
            return [(0.0, 0.0)] * len(shot.windows)
        q, plan, now, used = self.thing, [], 0.0, 0
        drives = [p for p in shot.pulses if p.ch == q.qubit_ch]
        stops = [w.t0 - q.delay for w in shot.windows] or [shot.period]
        for stop, w in zip(stops, shot.windows or (None,), strict=True):
            stop = max(stop, now)
            mine = [p for p in drives if now - 1e-9 <= p.t0 and p.end <= stop + 1e-9]
            used += len(mine)
            m = bloch_map(q, mine, now, stop)
            p0, p1 = ((1 - (m @ np.array([0, 0, z, 1.0]))[2]) / 2 for z in (1.0, -1.0))
            plan.append((p0, p1 - p0))
            now = stop + (w.length if w else 0.0)
        if used < len(drives):
            raise ValueError("a qubit pulse runs into a readout window or comes after the last one")
        return plan

    @staticmethod
    def _end(plan: list[tuple[float, float]], p: float) -> float:
        a, b = plan[-1]
        return a + b * p

    def _seen(self, shot: Shot, w: Window, traces: bool) -> tuple[float, np.ndarray, np.ndarray]:
        """The beat between tone and tuning, and the two possible views: as samples, or as running sums."""
        heard = next((p for p in shot.pulses if p.ch in self.wires.get(w.ro, ())), None)
        views = [self._field(shot, w, state) for state in (False, True)]
        if not traces:
            views = [np.concatenate([[0], np.cumsum(v)]) for v in views]
        return self.beat(heard.freq, w.freq) if heard else 0.0, *views

    def _read(self, view: tuple, w: Window, excited: bool, split: int, traces: bool) -> np.ndarray:
        """One pass through the window. The qubit changes state at sample `split`, which may be the end."""
        beat, first, then = view[0], view[1 + excited], view[2 - excited]
        spin = np.exp(2j * np.pi * (beat * self.clock % 1.0))
        if traces:
            y = np.concatenate([first[:split], then[split:]]) * spin
            noise = self.rng.normal(0, self.thing.noise, (w.n, 2))
        else:
            y = np.array([first[split] + then[-1] - then[split]]) * spin
            noise = self.rng.normal(0, self.thing.noise * np.sqrt(w.n), (1, 2))
        y = np.rint(np.column_stack([y.real, y.imag]) + noise).astype(np.int64)
        return y if traces else y[0]


def gaussian(sigma: float, length: float, peak: float, dt: float = 0.002) -> np.ndarray:
    """A Gaussian envelope for `Pulse`, in steps of dt."""
    n = int(round(length / dt))
    t = (np.arange(n) + 0.5) * dt - length / 2
    return peak * np.exp(-0.5 * (t / sigma) ** 2) + 0j
