# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The spectrum block that spectrumd sends: 64 bytes of header, then 4096 averaged powers.

    offset  type  field
    0       u32   magic, "SPC1"
    4       u16   header_bytes, 64. A later version may be longer: skip what you do not know
    6       u16   version, 1
    8       u32   seq            counts the runs of the instrument. A jump means runs you did not fetch
    12      u32   nfft           4096
    16      u32   avg_log2       this spectrum is the mean of 2^k frames
    20      u32   status         the STATUS register after the run: bit 2 overflow seen, bit 3 gap seen
    24      u64   time_ns        UTC at the end of the run. For people. Use seq for the order
    32      f64   fs_hz          complex sample rate
    40      f64   nco_hz         the RF frequency of bin 0
    48      u32   flags          bit 0: simulated, not measured
    52      u32   settings_id    grows by one with every change of settings
    56      u64   zero
    64      u64   power[nfft]    Q48.16, bin 0 first, exactly as the core's window holds it

Everything is little-endian. 0 dBFS is 2^58 (capstone/README.md).
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

HEADER = struct.Struct("<IHHIIIIQddIIQ")
MAGIC, VERSION, NFFT = 0x31435053, 1, 4096
SIMULATED = 1


@dataclass(frozen=True)
class Block:
    seq: int
    avg_log2: int
    status: int
    time_ns: int
    fs_hz: float
    nco_hz: float
    simulated: bool
    settings_id: int
    power: bytes                    # 32768 bytes

    def pack(self) -> bytes:
        return HEADER.pack(MAGIC, HEADER.size, VERSION, self.seq, NFFT, self.avg_log2, self.status, self.time_ns,
                           self.fs_hz, self.nco_hz, SIMULATED if self.simulated else 0, self.settings_id, 0) + self.power

    @classmethod
    def unpack(cls, b: bytes) -> "Block":
        if len(b) < HEADER.size:
            raise ValueError("too short for a header")
        magic, size, version, seq, nfft, k, status, t, fs, nco, flags, sid, _ = HEADER.unpack_from(b)
        if magic != MAGIC or version != VERSION:
            raise ValueError("not a spectrum block of version 1")
        if nfft != NFFT or len(b) != size + 8 * nfft:
            raise ValueError(f"{len(b)} bytes, expected {size + 8 * nfft}")
        return cls(seq, k, status, t, fs, nco, bool(flags & SIMULATED), sid, b[size:])


assert HEADER.size == 64
