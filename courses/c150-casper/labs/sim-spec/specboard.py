# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated RFSoC 4x2 that runs CASPER's published 2048-channel complex spectrometer.

The control logic follows the wiring of rfsoc4x2_tut_spec_cx.slx: a sync pulse every 2^30 clocks, an
accumulation counter that starts again at the first sync after a reset, a vector accumulator that is
cleared only by a new accumulation, eight shared BRAMs, and two snapshot blocks with one trigger.
The signal is made up: a tone at 800 MHz on input 0 and noise. Nothing here proves that a real board works.

`FakeTransport` is the plug for casperfpga: CasperFpga('sim', transport=FakeTransport, board=board).
"""
from __future__ import annotations

import struct
import time

import numpy as np

from fpg import parse_fpg

HZ = 245.76e6                   # fabric clock
SAMPLES = 8                     # complex samples in each clock
FS = SAMPLES * HZ               # 1966.08 MSPS
NCO = -983.04e6                 # the converter's mixer: 983.04 MHz lands in channel 0
CHANNELS, ROWS = 2048, 256      # rows: clocks for one spectrum, and words in each BRAM
SYNC_PERIOD = 1 << 30
TONE = 800e6
RUNNING = 0x80000000            # bit 31 of a snapshot's status
NOISE = 0.1 * 2**-5             # RMS of the noise in I and in Q, where 1 is full scale
# The same noise in one channel: 0.8055 is the sum of the filter's squared coefficients over 2048, the
# filter bank halves the amplitude, and the FFT halves at every stage.
NOISE_IN_A_CHANNEL = 2 * NOISE**2 * 0.8055 / 4 / CHANNELS


class VirtualClock:
    """Time that moves only when somebody sleeps or reads. Makes tests quick and repeatable."""

    def __init__(self):
        self.now = 0.0

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class RealClock:
    def time(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def pfb_gain(offset: np.ndarray, size: int = CHANNELS, taps: int = 4) -> np.ndarray:
    """Amplitude response of the 4-tap Hamming filter bank, `offset` channels from a channel's centre."""
    n = np.arange(taps * size)
    c = np.hamming(taps * size) * np.sinc((n + 0.5) / size - taps / 2)
    return np.abs(np.exp(2j * np.pi * np.outer(offset, n) / size) @ c) / c.sum()


class SpecBoard:
    """`hz` is the clock the fabric really gets. `latency` is the usual time of one read or write, in
    seconds. It varies a little, as on any network: nothing you do from Python happens on an exact clock."""

    def __init__(self, clock=None, hz: float = HZ, latency: float = 3e-4, sync_period: int = SYNC_PERIOD):
        self.clock, self.hz, self.latency, self.sync_period = clock or RealClock(), hz, latency, sync_period
        self.map: dict[str, tuple[int, int]] = {}
        self.jitter = np.random.default_rng(150)

    def _wait(self) -> None:
        self.clock.sleep(self.latency * self.jitter.uniform(0.9, 1.3))

    # ---- programming ----
    def program(self, raw: bytes) -> None:
        self.map = parse_fpg(raw).registers
        self.regs = {name: 0 for name, (_, size) in self.map.items() if size == 4}
        self.regs["sys_board_id"], self.regs["sys_rev"], self.regs["sys_rev_rcs"] = 166, 2 << 16, 1
        self.t0 = self.clock.time()
        self.next = 1
        self.origin = 0                 # the clock at which the accumulation counter was 1
        self.synced = False             # has a sync passed since the last counter reset?
        self.dumps, self.last_dump, self.spectra = 0, 0, 0
        self.capture = {s: {"armed": False, "start": None, "data": b"\0" * 0x40000} for s in ("bitfield_snapshot", "bitfield_snapshot1")}

    def cycles(self) -> int:
        return int((self.clock.time() - self.t0) * self.hz)

    # ---- acc_cntrl, the sync counter and the accumulation counter ----
    def run(self) -> int:
        """Let everything happen that happens up to now. `next` is the first clock not looked at yet."""
        end, regs = self.cycles(), self.regs
        while self.next <= end:
            sync = -(-self.next // self.sync_period) * self.sync_period
            length = regs["acc_len"] * ROWS
            match = self.origin + (length - 1) % (1 << 32)            # new_acc: the counter equals acc_len * 256
            while match < self.next:
                match += 1 << 32                                      # it is past that already: all the way round
            if length >= 1 << 32:
                match = end + sync                                    # a 32-bit counter never gets there
            if min(sync, match) > end:
                break
            if match < sync:
                n = 1 + (min(end, sync - 1) - match) // length if length else 1
                self._new_acc(match, n, length)
                self.next = self.origin
                continue
            if match == sync:
                self._new_acc(match, 1, length)
            if not regs["cnt_rst"] & 1:
                regs["sync_cnt"] += 1
                if not self.synced:                                   # the first sync since the reset:
                    self.synced, self.origin = True, sync + 1         # count from here, in step with the spectra
            self.next = sync + 1
        self.next = max(self.next, end + 1)
        return end

    def _new_acc(self, first: int, n: int, length: int) -> None:
        last = first + (n - 1) * length
        self.spectra = (length if n > 1 else last - self.last_dump) // ROWS
        self.last_dump, self.dumps, self.origin = last, self.dumps + n, last + 1
        if not self.regs["cnt_rst"] & 1:
            self.regs["acc_cnt"] = (self.regs["acc_cnt"] + n) & 0xFFFFFFFF

    # ---- reads and writes: bytes as the board's processor sees them, low byte of each 32-bit word first ----
    def write(self, name: str, offset: int, data: bytes) -> None:
        self._wait()
        now = self.run()
        self._size(name)
        if name not in self.regs:
            raise RuntimeError(f"{name}: this simulated board only takes writes to registers")
        value, old = struct.unpack("<I", data)[0], self.regs[name]
        if name in ("acc_cnt", "sync_cnt", "sys_board_id", "sys_rev", "sys_rev_rcs", "sys_clkcounter") or name.endswith("_status"):
            return                                                    # the logic drives these: a write changes nothing
        self.regs[name] = value
        if name == "cnt_rst" and value & 1:
            self.regs["acc_cnt"] = self.regs["sync_cnt"] = 0
            self.synced = False
        if name == "snapshot_ctrl" and value & 1 and not old & 1:     # one trigger for both snapshots
            for snap in self.capture:
                self._trigger(snap, now)
        if name.endswith("_ss_ctrl") and value & 1 and not old & 1:
            snap = self.capture[name[:-len("_ss_ctrl")]]
            snap.update(armed=True, start=None)
            if value & 2:
                self._trigger(name[:-len("_ss_ctrl")], now)

    def _size(self, name: str) -> int:
        if name not in self.map:
            raise RuntimeError(f"register {name} not defined")
        return self.map[name][1]

    def read(self, name: str, offset: int, size: int) -> bytes:
        now, total = self.run(), self._size(name)
        if name in self.regs:
            if name == "sys_clkcounter":
                self.regs[name] = now & 0xFFFFFFFF
            if name.endswith("_ss_status"):
                snap = self.capture[name[:-len("_ss_status")]]
                full = snap["start"] is not None and now >= snap["start"] + (1 << 14)
                self.regs[name] = 0x40000 if full else RUNNING | (min(now - snap["start"], (1 << 14) - 1) * 16 if snap["start"] is not None else 0)
            data = struct.pack("<I", self.regs[name])
        elif name.startswith("q"):
            data = to_bus(self.spectrum_words(int(name[1:]) - 1), 64)
        elif name.endswith("_ss_bram"):
            data = self.capture[name[:-len("_ss_bram")]]["data"]
        else:                                                         # sys, the whole block
            words = {off: self.regs[n] for n, off in (("sys_board_id", 0), ("sys_rev", 4), ("sys_rev_rcs", 12), ("sys_scratchpad", 16))}
            data = b"".join(struct.pack("<I", words.get(o, 0)) for o in range(0, total, 4))
        self._wait()
        return data[offset:offset + size]

    # ---- what the signal chain would have put there ----
    def spectrum(self) -> np.ndarray:
        """The last finished accumulation, 2048 channels in order, in units of the accumulator (2^-34)."""
        if not self.dumps:
            return np.zeros(CHANNELS)
        rng = np.random.default_rng(self.dumps)
        power = np.full(CHANNELS, NOISE_IN_A_CHANNEL)
        if self.regs["adc_chan_sel"] & 3 == 0:
            k = ((TONE + NCO) / FS * CHANNELS) % CHANNELS
            near = np.arange(int(k) - 2, int(k) + 4)
            power[near % CHANNELS] += 10 ** (-26 / 10) * pfb_gain(near - k) ** 2
        return power * self.spectra * 2.0**34 * (1 + rng.standard_normal(CHANNELS) / np.sqrt(max(self.spectra, 1)))

    def spectrum_words(self, port: int) -> list[int]:
        words = np.maximum(self.spectrum()[port::SAMPLES], 0)
        if not self.synced:                                           # no sync since the reset: rows start anywhere
            words = np.roll(words, 83)
        return [int(w) for w in words]

    def samples(self, start_clock: int, clocks: int) -> np.ndarray:
        """16-bit I and Q, shape (clocks, 8, 2)."""
        n = (start_clock * SAMPLES + np.arange(clocks * SAMPLES)).astype(float)
        rng = np.random.default_rng(start_clock & 0xFFFFFFFF)
        x = NOISE * rng.standard_normal((len(n), 2))
        if self.regs["adc_chan_sel"] & 3 == 0:
            phase = 2 * np.pi * ((TONE + NCO) / FS * n % 1.0)
            x += 0.1 * np.stack([np.cos(phase), np.sin(phase)], axis=1)
        return np.round(x * 2**15).astype(np.int16).reshape(clocks, SAMPLES, 2)

    def _trigger(self, name: str, now: int) -> None:
        snap = self.capture[name]
        if not snap["armed"] or snap["start"] is not None:
            return
        half = slice(0, 4) if name == "bitfield_snapshot" else slice(4, 8)        # [hi]: samples 0 to 3, [lo]: 4 to 7
        words = self.samples(now, 1 << 14)[:, half].astype(">i2").tobytes()       # the oldest sample is in the top bits
        snap.update(start=now, data=np.frombuffer(words, ">u4").astype("<u4").tobytes())


def to_bus(words: list[int], width: int) -> bytes:
    """What the shared BRAM block does: the TOP 32 bits of each word go to the LOWEST address."""
    parts = range(width - 32, -1, -32)
    return struct.pack(f"<{len(words) * width // 32}I", *[(w >> s) & 0xFFFFFFFF for w in words for s in parts])


class FakeTransport:
    """The methods CasperFpga calls on a transport, with the signatures of casperfpga's transport.py."""

    def __init__(self, **kwargs):
        self.host, self.board = kwargs.get("host", "sim"), kwargs["board"]
        self.bitstream = self.memory_devices = self.platform = None
        self.calls: list[tuple] = []

    def _need_design(self) -> None:
        if not self.board.map:
            raise RuntimeError("fpga not programmed")

    def is_connected(self, **_) -> bool:
        return True

    def is_running(self) -> bool:
        return bool(self.board.map)

    def listdev(self) -> list[str]:
        self._need_design()
        return list(self.board.map)

    def read(self, device_name, size, offset=0, **_) -> bytes:
        self._need_design()
        self.calls.append(("read", device_name, offset, size))
        return self.board.read(device_name, offset, size)

    def blindwrite(self, device_name, data, offset=0, **_) -> None:
        self._need_design()
        assert len(data) % 4 == 0 and offset % 4 == 0, "You must write 32-bit-bounded words!"
        self.calls.append(("write", device_name, offset, bytes(data)))
        self.board.write(device_name, offset, data)

    def upload_to_ram_and_program(self, filename, port=-1, timeout=10, wait_complete=True, skip_verification=False, **_) -> bool:
        with open(filename, "rb") as f:
            self.board.program(f.read())
        self.bitstream = filename
        return True

    def get_system_information_from_transport(self):
        return self.bitstream, None

    def post_get_system_information(self) -> None:
        pass

    def test_connection(self) -> bool:
        for value in (0xA5A5A5, 0):
            self.blindwrite("sys_scratchpad", struct.pack(">I", value))
            if self.read("sys_scratchpad", 4) != struct.pack(">I", value):
                raise RuntimeError("cannot write scratchpad")
        return True

    def deprogram(self) -> None:
        self.board.map = {}

    def connect(self, timeout=None) -> None:
        pass

    disconnect = connect
