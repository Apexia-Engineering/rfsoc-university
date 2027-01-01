#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A simulated CASPER board: practise casperfpga with no hardware.

    python3 simboard.py                       a healthy board on 127.0.0.1, port 7147
    python3 simboard.py --fault no-clock      one with a fault, to learn what it looks like
    python3 simboard.py --mystery 3           one with a fault it does not name

It speaks KATCP, the line-based text protocol CASPER boards speak, so the real casperfpga library
connects to it exactly as it connects to a board: program it with an .fpg, list its registers, read
and write them, estimate its clock. It models the RFSoC 4x2 platform tutorial design: an adder, a
counter and the sys registers. It does not model RF, and nothing here proves your board works.
Standard library only.
"""
from __future__ import annotations

import argparse
import re
import socket
import socketserver
import struct
import threading
import time

BOARD_ID = 166                 # 0xA6, the RFSoC 4x2 in casperfpga's table
REV = 2 << 16                  # the platform block sets revision 2.0
REV_RCS = 1
MASK = 0xFFFFFFFF
PL_MHZ = 122.88                # what the 4x2's clock chip sends the fabric
FAULTS = {
    "none": "a healthy board",
    "no-clock": "nobody programmed the clock chip, so the fabric gets no clock",
    "half-clock": "the clock chip sends half the frequency the design was built for",
    "slow-link": "a healthy board behind a slow network: 20 ms more for each read",
    "all-zero": "every read returns zeros",
    "all-ones": "every read returns ones",
}
MYSTERIES = {1: "no-clock", 2: "slow-link", 3: "half-clock", 4: "all-zero", 5: "none", 6: "all-ones"}


class Board:
    """The design's behaviour. `clock` can be replaced, so tests need not wait for real time.

    The fabric clock is the clock the board supplies times a ratio fixed when the .fpg was built
    (the MMCM's settings). So a design built for other clocks runs at the wrong speed, as it would
    on a real board. One thing is simpler here: a real MMCM only locks inside its frequency range.
    """

    def __init__(self, fault: str = "none", pl_mhz: float = PL_MHZ, latency: float = 0.0, clock=time.monotonic):
        self.fault = fault
        self.pl_hz = pl_mhz * 1e6 * {"no-clock": 0.0, "half-clock": 0.5}.get(fault, 1.0)
        self.hz = 0.0                                                 # the fabric clock, set by program()
        self.latency = 0.02 if fault == "slow-link" else latency      # seconds added to each read
        self.clock = clock
        self.map: dict[str, tuple[int, int]] = {}
        self.meta: list[list[str]] = []
        self.regs: dict[str, int] = {}
        self.t0 = self.count_from = 0.0
        self.count = 0

    @property
    def programmed(self) -> bool:
        return bool(self.map)

    def program(self, fpg: bytes) -> None:
        """Take the register map from the header. The configuration data is not looked at."""
        text, found, _ = fpg.partition(b"?quit\n")
        if not text.startswith(b"#!/bin/kcpfpg") or not found:
            raise ValueError("not an .fpg")
        lines = [ln.split("\t") for ln in text.decode("latin-1").splitlines()]
        self.map = {ln[1]: (int(ln[2], 16), int(ln[3], 16)) for ln in lines if ln[0] == "?register"}
        self.meta = [ln[1:] for ln in lines if ln[0] == "?meta"]
        self.regs = {name: 0 for name in self.map}
        rate = {m[2]: float(m[3]) for m in self.meta if m[1] == "xps:xsg" and m[2] in ("clk_rate", "pl_clk_rate")}
        self.hz = self.pl_hz * rate["clk_rate"] / rate["pl_clk_rate"]
        self.t0 = self.clock()
        self.count, self.count_from = 0, self.t0

    def _counter(self) -> int:
        """The tutorial's counter: bit 0 of counter_ctrl enables it, bit 1 holds it at zero."""
        now, ctrl = self.clock(), self.regs.get("counter_ctrl", 0)
        if self.hz == 0:
            return 0                                                  # no edges, so nothing ever happened
        if ctrl & 2:
            self.count = 0
        elif ctrl & 1:
            self.count += int((now - self.count_from) * self.hz)
        self.count_from = now
        return self.count & MASK

    def _word(self, name: str) -> int:
        if self.fault == "all-zero":
            return 0
        if self.fault == "all-ones":
            return MASK
        if name == "sys_board_id":
            return BOARD_ID
        if name == "sys_rev":
            return REV
        if name == "sys_rev_rcs":
            return REV_RCS
        if name == "sys_clkcounter":
            return int((self.clock() - self.t0) * self.hz) & MASK
        if name == "counter_value":
            return self._counter()
        if name == "sum_a_b":                                         # the adder saturates, as in the tutorial
            return 0 if self.hz == 0 else min(self.regs["ain"] + self.regs["bin"], MASK)
        return self.regs[name]

    def read(self, name: str, offset: int, size: int) -> bytes:
        """Bytes as the processor sees them in memory: the low byte of each word first."""
        time.sleep(self.latency / 2)
        if name == "sys":                                             # the whole sys block, word by word
            words = [self._word(n) if n else 0 for n in
                     ("sys_board_id", "sys_rev", None, "sys_rev_rcs", "sys_scratchpad", "sys_clkcounter", None, None)]
        else:
            words = [self._word(name)]
        time.sleep(self.latency / 2)
        return struct.pack(f"<{len(words)}I", *words)[offset:offset + size]

    def write(self, name: str, offset: int, data: bytes) -> None:
        if name in ("ain", "bin", "counter_ctrl", "sys_scratchpad"):  # the others are read-only
            self._counter()                                           # count up to now under the old setting
            self.regs[name] = struct.unpack("<I", data[:4])[0]


# ---- KATCP: ?request args, then any number of #inform lines, then !reply ok|fail args ----
ESC = {b"\\": b"\\\\", b" ": b"\\_", b"\0": b"\\0", b"\n": b"\\n", b"\r": b"\\r", b"\x1b": b"\\e", b"\t": b"\\t"}
UNESC = {**{v[1:]: k for k, v in ESC.items()}, b"@": b""}


def escape(arg) -> bytes:
    raw = arg if isinstance(arg, bytes) else str(arg).encode()
    return re.sub(rb"[\\ \0\n\r\x1b\t]", lambda m: ESC[m.group()], raw) or b"\\@"


def unescape(raw: bytes) -> bytes:
    return re.sub(rb"\\(.)", lambda m: UNESC[m.group(1)], raw, flags=re.S)


class Session(socketserver.StreamRequestHandler):
    disable_nagle_algorithm = True

    def send(self, kind: str, name: str, *args) -> None:
        with self.lock:
            self.wfile.write(b" ".join([(kind + name).encode(), *map(escape, args)]) + b"\n")

    def handle(self) -> None:
        self.lock = threading.Lock()
        self.send("#", "version-connect", "katcp-protocol", "4.9-M")
        self.send("#", "version-connect", "katcp-device", "simulated-rfsoc4x2")
        try:
            for line in self.rfile:
                words = line.strip().split(b" ")
                if words[0].startswith(b"?"):
                    self.dispatch(words[0][1:].decode(), [unescape(w) for w in words[1:]])
        except OSError:
            pass                                                      # the client hung up

    def dispatch(self, name: str, args: list[bytes]) -> None:
        board: Board = self.server.board
        reply = lambda *a: self.send("!", name, *a)                   # noqa: E731

        def fail(why: str) -> None:
            self.send("#", "log", "error", "0", "raw", why)
            reply("fail")

        if name == "watchdog":
            return reply("ok")
        if name in ("status", "fpgastatus"):
            return reply("ok") if board.programmed else reply("fail", "program")
        if name == "progremote":
            return self.receive(int(args[0]))
        if name not in ("listdev", "read", "write", "meta", "tap-info", "progdev"):
            return reply("invalid", "unknown command")
        if name == "tap-info":
            return reply("ok", 0)
        if not board.programmed:
            return fail("fpga not programmed")
        if name == "progdev":
            board.map = {}
            return reply("ok")
        if name == "listdev":
            how = args[0] if args else b""
            for reg, (addr, size) in board.map.items():
                extra = {b"size": [f"{size}:0"], b"detail": [f"0x{addr:x}:0"]}.get(how, [])
                self.send("#", "listdev", reg, *extra)
            return reply("ok", len(board.map))
        if name == "meta":
            for m in board.meta:
                self.send("#", "meta", *[x.replace("\\_", " ") for x in m])
            return reply("ok", len(board.meta))
        reg = args[0].decode()
        if reg not in board.map:
            return fail(f"register {reg} not defined")
        if name == "read":
            return reply("ok", board.read(reg, int(args[1]), int(args[2])))
        board.write(reg, int(args[1]), args[2])
        reply("ok")

    def receive(self, port: int) -> None:
        """Programming: open a port, answer ok, take the file from it, then announce #fpga ready."""
        listener = socket.create_server((self.server.server_address[0], port))
        listener.settimeout(10)

        def take() -> None:
            with listener:
                try:
                    conn, _ = listener.accept()
                    with conn:
                        chunks = iter(lambda: conn.recv(1 << 16), b"")
                        self.server.board.program(b"".join(chunks))
                    self.send("#", "fpga", "ready")
                except (OSError, ValueError) as e:
                    self.send("#", "log", "error", "0", "raw", f"programming failed: {e}")

        threading.Thread(target=take, daemon=True).start()
        self.send("!", "progremote", "ok")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, board: Board, host: str = "127.0.0.1", port: int = 7147):
        super().__init__((host, port), Session)
        self.board = board


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fault", choices=FAULTS, default="none", help="; ".join(f"{k}: {v}" for k, v in FAULTS.items()))
    ap.add_argument("--mystery", type=int, choices=sorted(MYSTERIES), help="a fault chosen for you and not named")
    ap.add_argument("--pl-mhz", type=float, default=PL_MHZ, help="the clock the board supplies to the fabric")
    ap.add_argument("--port", type=int, default=7147)
    args = ap.parse_args()
    fault = MYSTERIES[args.mystery] if args.mystery else args.fault
    try:
        server = Server(Board(fault, args.pl_mhz), port=args.port)
    except OSError as e:
        raise SystemExit(f"cannot open port {args.port}: {e.strerror}. Is another simulated board running?")
    with server:
        name = f"mystery {args.mystery}" if args.mystery else f"fault: {fault}"
        print(f"simulated RFSoC 4x2 on 127.0.0.1:{args.port} ({name}). Ctrl+C stops it.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
