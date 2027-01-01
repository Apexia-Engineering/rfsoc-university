#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A few of casperfpga's calls in plain Python, for machines where casperfpga is not installed.

Same method names, same meaning: is_connected, is_running, listdev, read, read_uint, read_int,
write_int, upload_to_ram_and_program, estimate_fpga_clock. Use casperfpga for real work. This one
exists so the labs run anywhere, and so you can read a whole KATCP client in one sitting.
"""
from __future__ import annotations

import random
import socket
import struct
import time

from simboard import escape, unescape


class KatcpFail(RuntimeError):
    pass


class MiniFpga:
    def __init__(self, host: str, port: int = 7147, timeout: float = 10.0):
        self.host = host
        self.sock = socket.create_connection((host, port), timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.lines = self.sock.makefile("rb")
        self.informs: list[tuple[str, list[bytes]]] = []
        self.is_little_endian = False
        self.find_byte_order()

    def close(self) -> None:
        self.lines.close()
        self.sock.close()

    # ---- the protocol ----
    def _next(self) -> tuple[bytes, str, list[bytes]]:
        line = self.lines.readline()
        if not line:
            raise ConnectionError("the board closed the connection")
        words = line.rstrip(b"\n").split(b" ")
        return words[0][:1], words[0][1:].decode(), [unescape(w) for w in words[1:]]

    def request(self, name: str, *args) -> tuple[list[bytes], list[list[bytes]]]:
        """Send ?name args. Return the reply's arguments after ok, and the informs that came first."""
        self.sock.sendall(b" ".join([b"?" + name.encode(), *map(escape, args)]) + b"\n")
        informs, why = [], ""
        while True:
            kind, got, words = self._next()
            if kind == b"#" and got == "log":
                why = words[-1].decode()
            elif kind == b"#" and got == name:
                informs.append(words)
            elif kind == b"#":
                self.informs.append((got, words))
            elif kind == b"!" and got == name:
                if words[0] != b"ok":
                    raise KatcpFail(f"?{name}: {words[0].decode()} {why}".rstrip())
                return words[1:], informs

    # ---- the calls casperfpga has ----
    def is_connected(self) -> bool:
        return self.request("watchdog") is not None

    def is_running(self) -> bool:
        try:
            self.request("fpgastatus")
        except KatcpFail:
            return False
        return True

    def listdev(self) -> list[str]:
        return [words[0].decode() for words in self.request("listdev")[1]]

    def raw_read(self, name: str, size: int = 4, offset: int = 0) -> bytes:
        """The bytes as they came over the network, before any byte swap."""
        return self.request("read", name, offset, size)[0][0]

    def read(self, name: str, size: int, offset: int = 0) -> bytes:
        return self._swap(self.raw_read(name, size, offset))

    def _swap(self, data: bytes) -> bytes:
        if not self.is_little_endian:
            return data
        return b"".join(data[i:i + 4][::-1] for i in range(0, len(data), 4))

    def read_uint(self, name: str, word_offset: int = 0) -> int:
        return struct.unpack(">I", self.read(name, 4, 4 * word_offset))[0]

    def read_int(self, name: str, word_offset: int = 0) -> int:
        return struct.unpack(">i", self.read(name, 4, 4 * word_offset))[0]

    def write_int(self, name: str, value: int) -> None:
        data = struct.pack(">i" if value < 0 else ">I", value)
        self.request("write", name, 0, self._swap(data))
        back = self.read(name, 4)
        if back != data:
            raise ValueError(f"wrote 0x{data.hex()} to {name} but read back 0x{back.hex()}")

    def find_byte_order(self) -> None:
        """casperfpga's rule: a board ID that is 0, or has a bit set in its top byte, was swapped."""
        self.is_little_endian = False
        try:
            board_id = self.read_uint("sys_board_id")
        except KatcpFail:
            return                                       # not programmed yet: ask again after programming
        self.is_little_endian = board_id == 0 or board_id >> 24 > 0

    def upload_to_ram_and_program(self, filename: str) -> bool:
        with open(filename, "rb") as f:
            data = f.read()
        port = random.randint(20000, 30000)
        self.request("progremote", port)
        with socket.create_connection((self.host, port), 10) as s:
            s.sendall(data)
        while True:
            kind, got, words = self._next()
            if got == "fpga" and words[0] == b"ready":
                break
            if got == "log" and b"failed" in words[-1]:
                raise KatcpFail(words[-1].decode())
        self.find_byte_order()
        return True

    def estimate_fpga_clock(self) -> float:
        """As casperfpga does it: read, sleep 2 s, read, divide by exactly 2 s."""
        first = self.read_uint("sys_clkcounter")
        time.sleep(2.0)
        second = self.read_uint("sys_clkcounter")
        return ((second - first) % 2**32) / 2.0 / 1e6
