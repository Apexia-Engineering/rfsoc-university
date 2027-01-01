# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The part of casperfpga that this course uses, in plain Python, for machines without casperfpga.

Same names, arguments and results as CASPER's library (branch py38), written from its behaviour. The
tests run on both when casperfpga is installed. Use the real one for real work.
"""
from __future__ import annotations

import re
import struct
import time
from pathlib import Path
from types import SimpleNamespace

from fpg import parse_fpg

SYS_REGISTERS = ("sys_board_id", "sys_rev", "sys_rev_rcs", "sys_scratchpad", "sys_clkcounter")


def clean_list(text: str) -> list[str]:
    """'[start, gain]' or '[start gain]' as a list. Simulink gives the top bits first."""
    return [t for t in re.split(r"[\s,]+", str(text).strip("[] ")) if t]


def to_number(word: int, bits: int, bin_pt: int, signed: bool):
    """Raw bits to a number: an int if there are no fraction bits, otherwise a float."""
    word &= (1 << bits) - 1
    if signed and word >> (bits - 1):
        word -= 1 << bits
    return word / 2**bin_pt if bin_pt else word


def to_bits(value, bits: int, bin_pt: int, signed: bool) -> int:
    """A number to raw bits: rounded, and limited to what fits. It does not complain when it limits."""
    if not signed and value < 0:
        raise ValueError(f"Cannot represent negative number ({value:f}) in ufix{bits}.{bin_pt}")
    lo, hi = (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)
    return min(hi, max(lo, round(value * 2**bin_pt))) & ((1 << bits) - 1)


class Register:
    def __init__(self, fpga: "MiniCasper", name: str, info: dict):
        self.parent, self.name = fpga, name
        names = clean_list(info.get("names", "reg"))
        columns = [[int(v) for v in clean_list(info.get(k, "0"))] for k in ("bitwidths", "bin_pts", "arith_types")]
        columns = [c * len(names) if len(c) == 1 else c for c in columns]
        self.fields, at = {}, 0
        for field, bits, bin_pt, kind in reversed(list(zip(names, *columns))):        # the LAST name has the lowest bits
            self.fields[field] = (at, bits, bin_pt, kind == 1)
            at += bits

    def read_uint(self) -> int:
        return self.parent.read_uint(self.name)

    def write_int(self, value: int, blindwrite: bool = False) -> None:
        self.parent.write_int(self.name, value, blindwrite=blindwrite)

    def read(self) -> dict:
        word = self.read_uint()
        return {"data": {f: to_number(word >> at, bits, bp, s) for f, (at, bits, bp, s) in self.fields.items()}, "timestamp": time.time()}

    def write(self, **values) -> None:
        unknown = set(values) - set(self.fields)
        if unknown:
            raise ValueError(f"Field {unknown.pop()} not found in register {self.name} on host {self.parent.host}")
        now = self.read()["data"]
        again = {f: now[f] for f, v in values.items() if v == "pulse"}
        new = {f: (not now[f]) if values.get(f) in ("pulse", "toggle") else values.get(f, now[f]) for f in self.fields}
        self.write_int(sum(to_bits(new[f], bits, bp, s) << at for f, (at, bits, bp, s) in self.fields.items()))
        if again:
            self.write(**again)


class Snap:
    def __init__(self, fpga: "MiniCasper", name: str, info: dict):
        self.parent, self.name = fpga, name
        self.width_bits = int(info["data_width"])
        self.length_bytes = (1 << int(info["nsamples"])) * self.width_bits // 8

    def arm(self, man_trig: bool = False, man_valid: bool = False, offset: int = -1, circular_capture: bool = False) -> None:
        bits = man_trig << 1 | man_valid << 2 | circular_capture << 3
        for enable in (0, 1):                                         # the block starts on the rising edge of bit 0
            self.parent.write_int(f"{self.name}_ctrl", enable | bits)

    def read_raw(self, man_trig=False, man_valid=False, timeout=-1, offset=-1, read_nowait=False, circular_capture=False, arm=True):
        if arm:
            self.arm(man_trig, man_valid, offset, circular_capture)
        clock, status = self.parent.clock, f"{self.name}_status"
        start, seen = clock.time(), RUNNING
        while not read_nowait and seen & RUNNING and (timeout < 0 or clock.time() - start < timeout):
            seen = self.parent.read_uint(status)
        now = self.parent.read_uint(status)
        length = self.length_bytes if read_nowait else seen & 0x7FFFFFFF
        if not read_nowait and (now & RUNNING or length == 0):
            said = f"Returned 0 bytes after timeout {timeout:2.2f} seconds." if length == 0 else f"stopped at {length} bytes."
            raise RuntimeError(f"Snap {self.name} error: {said} Addr at stop time: {length}. "
                               f"Now: Still running :{'yes' if now & RUNNING else 'no'}, addr: {now & 0x7FFFFFFF}.")
        return {"data": self.parent.read(f"{self.name}_bram", length), "length": length, "offset": 0, "extra_value": None}, time.time()


RUNNING = 0x80000000


class MiniCasper:
    def __init__(self, host: str, transport, **kwargs):
        self.host, self.transport = host, transport(host=host, **kwargs)
        self.clock = getattr(getattr(self.transport, "board", None), "clock", time)
        self._forget()
        self._detect_little_endianness()

    def _forget(self) -> None:
        self.registers, self.snapshots, self.system_info = SimpleNamespace(), SimpleNamespace(), {}

    # ---- bytes: casperfpga hands out the high byte first, whatever the board does ----
    def _flip(self, data: bytes) -> bytes:
        if not self.is_little_endian:
            return data
        assert len(data) % 4 == 0, "Can only read multiples of 4 bytes because CasperFpga is doing an endianness flip"
        return b"".join(data[i:i + 4][::-1] for i in range(0, len(data), 4))

    def _detect_little_endianness(self) -> None:
        """A board ID of zero, or with something in its top byte, can only be a small number reversed."""
        self.is_little_endian = False
        try:
            board_id = self.read_uint("sys_board_id")
        except RuntimeError:                                          # nothing is programmed yet
            return
        self.is_little_endian = board_id == 0 or board_id >> 24 > 0

    def read(self, device_name: str, size: int, offset: int = 0) -> bytes:
        return self._flip(self.transport.read(device_name, size, offset))

    def blindwrite(self, device_name: str, data: bytes, offset: int = 0) -> None:
        self.transport.blindwrite(device_name, self._flip(data), offset)

    def write(self, device_name: str, data: bytes, offset: int = 0) -> None:
        self.blindwrite(device_name, data, offset)
        back = self.read(device_name, len(data), offset)
        if back != data:
            raise ValueError(f"Verification of write to {device_name} at offset {offset} failed. Wrote 0x{data[:4].hex()}... "
                             f"but got back 0x{back[:4].hex()}.")

    def read_uint(self, device_name: str, word_offset: int = 0) -> int:
        return struct.unpack(">I", self.read(device_name, 4, word_offset * 4))[0]

    def read_int(self, device_name: str, word_offset: int = 0) -> int:
        return struct.unpack(">i", self.read(device_name, 4, word_offset * 4))[0]

    def write_int(self, device_name: str, integer: int, blindwrite: bool = False, word_offset: int = 0) -> None:
        data = struct.pack(">i" if integer < 0 else ">I", integer)
        (self.blindwrite if blindwrite else self.write)(device_name, data, word_offset * 4)

    # ---- the design ----
    def is_connected(self) -> bool:
        return self.transport.is_connected()

    def is_running(self) -> bool:
        return self.transport.is_running()

    def listdev(self) -> list[str]:
        return self.transport.listdev()

    def test_connection(self) -> bool:
        return self.transport.test_connection()

    def upload_to_ram_and_program(self, filename: str) -> bool:
        self.transport.upload_to_ram_and_program(filename)
        self.get_system_information(filename)
        return True

    def get_system_information(self, filename: str) -> None:
        fpg = parse_fpg(Path(filename).read_bytes())
        self._forget()
        for name, info in fpg.tagged("xps:sw_reg").items():
            setattr(self.registers, name, Register(self, name, info))
        for name in SYS_REGISTERS:
            setattr(self.registers, name, Register(self, name, {"names": "reg", "bitwidths": 32}))
        for name, info in fpg.tagged("casper:snapshot").items():
            setattr(self.snapshots, name, Snap(self, name, info))
        self.system_info = fpg.meta.get("77777", {})
        self._detect_little_endianness()

    def estimate_fpga_clock(self) -> float:
        first = self.read_uint("sys_clkcounter")
        self.clock.sleep(2.0)
        return (self.read_uint("sys_clkcounter") - first) % 2**32 / 2e6


def connect(board, host: str = "sim"):
    """The real CasperFpga if it is installed and time is real, otherwise this one. Same calls either way."""
    from specboard import FakeTransport, RealClock
    if isinstance(board.clock, RealClock):
        try:
            import casperfpga
            return casperfpga.CasperFpga(host, transport=FakeTransport, board=board)
        except ImportError:
            pass
    return MiniCasper(host, FakeTransport, board=board)
