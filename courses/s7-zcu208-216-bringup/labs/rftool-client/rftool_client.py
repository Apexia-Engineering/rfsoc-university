#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S7 module 3: ask the RF Data Converter Evaluation Tool's board software for its status.

    python3 rftool_client.py --board zcu216                     status of every tile and the clocks
    python3 rftool_client.py --board zcu216 --ip 192.168.1.60   a board on another address
    python3 rftool_client.py --send "GetPLLLockStatus 0 2"      one command from UG1433, as typed
    python3 rftool_client.py --fake zcu208                      the same report from a pretend board

The board runs a program called rftool. It takes one line of text per command on TCP port 8081
and answers with one line (AMD UG1433, "Protocol Specifications"). Needs only Python 3, on
any computer that reaches the board. Close AMD's GUI first, so two programs do not talk at once.
Commands that begin with Get only read. Set commands and RfclkWriteReg change the hardware.
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading

PORT = 8081                                  # control port; 8082 carries samples
ADDRESS = "169.254.10.2"                     # the address AMD's SD card image gives itself
BOARD_ID = {"zcu216": 3, "zcu208": 4}        # Board_id in UG1433's board control commands
STATES = [(2, "configuring, or waiting for its supplies"), (5, "supplies and bias settling"),
          (10, "waiting for a clock or for its PLL"), (13, "calibrating, or input common mode out of range"),
          (14, "waiting for the stream clock and reset"), (15, "running")]
FIELDS = ("enabled", "state", "blocks", "powered", "pll")


class RftoolError(RuntimeError):
    """The board answered with an error line."""


class Rftool:
    def __init__(self, ip: str = ADDRESS, port: int = PORT, timeout: float = 5.0):
        self._sock = socket.create_connection((ip, port), timeout=timeout)
        self._file = self._sock.makefile("rb")

    def __enter__(self) -> "Rftool":
        return self

    def __exit__(self, *exc) -> None:
        self._file.close()
        self._sock.close()

    def send(self, command: str) -> list[str]:
        """Send one command and return the words of the answer after the command's own name."""
        self._sock.sendall((command.strip() + "\n").encode("ascii"))
        line = self._file.readline().decode("ascii", "replace").strip()
        if not line:
            raise RftoolError(f"no answer to '{command}': the connection closed")
        if line.startswith("ERROR"):
            raise RftoolError(line)
        words = line.split()
        if words[0].lower() != command.split()[0].lower():
            raise RftoolError(f"asked for {command.split()[0]}, got '{line}'")
        return words[1:]


def explain(state: int) -> str:
    """PG269's power-on sequence in a few words."""
    return next((text for top, text in STATES if state <= top), "not a state PG269 lists")


def tiles(words: list[str]) -> list[dict]:
    """GetIPStatus: five numbers for each DAC tile, five for each ADC tile, then the IP state."""
    v = [int(w, 0) for w in words]
    if len(v) != 41:
        raise RftoolError(f"GetIPStatus gave {len(v)} numbers, expected 41")
    out = []
    for k in range(8):
        kind, number = ("DAC", 228 + k) if k < 4 else ("ADC", 224 + k - 4)
        out.append({"tile": f"{kind} {number}", **dict(zip(FIELDS, v[5 * k:5 * k + 5]))})
    return out


def report(tool: Rftool, board: str) -> tuple[str, bool]:
    """The status page, and whether everything that should run is running."""
    lines = ["design    " + " ".join(tool.send("Version"))]
    lmk = tool.send(f"GetExtParentClkConfig {BOARD_ID[board]}")
    lines.append(f"LMK04828  {' '.join(lmk)}")
    good = True
    for t in tiles(tool.send("GetIPStatus")):
        if not t["enabled"]:
            lines.append(f"{t['tile']}   not in this design")
            continue
        # A tile cannot finish its start-up without a clock, so the state decides. A running tile whose
        # PLL is not locked is one that takes its sample clock from outside or from another tile.
        ok = t["state"] == 15
        good &= ok
        pll = "locked" if t["pll"] else "not in use" if ok else "NOT locked"
        lines.append(f"{t['tile']}   state {t['state']:2d}  {explain(t['state'])};  PLL {pll}")
    lines.append("all tiles running" if good else "NOT READY: fix the first tile above that is not running")
    return "\n".join(lines), good


# ---------------------------------------------------------------- a pretend board, for tests and for practice

class FakeBoard:
    """Answers the few commands this script uses, in the format UG1433 describes."""

    def __init__(self, board: str = "zcu208", states: dict[str, tuple[int, int]] | None = None):
        self.board = board
        self.states = states or {}            # tile name to (state, pll); the rest are running
        self._srv = socket.create_server(("127.0.0.1", 0))
        self.port = self._srv.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def answer(self, line: str) -> str:
        cmd, *args = line.split()
        if cmd == "Version":
            return "Version pretend-board"
        if cmd == "GetExtParentClkConfig":
            if len(args) != 1:
                return f"ERROR: {cmd}: Invalid Number of Arguments"
            return f"{cmd} 245.760000" if int(args[0]) == BOARD_ID[self.board] else f"ERROR: {cmd}: wrong board"
        if cmd == "GetPLLLockStatus":                      # type 0 is ADC, 1 is DAC; 2 means locked, 1 unlocked
            if len(args) != 2:
                return f"ERROR: {cmd}: Invalid Number of Arguments"
            kind, tile = int(args[0]), int(args[1])
            pll = self.states.get(f"DAC {228 + tile}" if kind else f"ADC {224 + tile}", (15, 1))[1]
            return f"{cmd} {kind} {tile} {2 if pll else 1}"
        if cmd == "GetIPStatus":
            v: list[int] = []
            for name in [f"DAC {n}" for n in range(228, 232)] + [f"ADC {n}" for n in range(224, 228)]:
                state, pll = self.states.get(name, (15, 1))
                v += [1, state, 15, int(state == 15), pll]
            return f"{cmd} " + " ".join(map(str, v + [1]))
        return f"ERROR: {cmd}: Invalid Command"

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self._srv.accept()
            except OSError:
                return
            with conn, conn.makefile("rwb") as f:
                for raw in f:
                    f.write((self.answer(raw.decode("ascii").strip()) + "\n").encode("ascii"))
                    f.flush()

    def close(self) -> None:
        self._srv.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", choices=sorted(BOARD_ID), default="zcu208")
    ap.add_argument("--ip", default=ADDRESS, help=f"the board's address (default {ADDRESS})")
    ap.add_argument("--send", help="send one command and print the answer")
    ap.add_argument("--fake", choices=sorted(BOARD_ID), help="use a pretend board on this computer")
    a = ap.parse_args(argv)
    fake = FakeBoard(a.fake) if a.fake else None
    board, ip, port = (a.fake, "127.0.0.1", fake.port) if fake else (a.board, a.ip, PORT)
    if fake:
        print("PRETEND BOARD: nothing below came from hardware.")
    try:
        with Rftool(ip, port) as tool:
            if a.send:
                print(" ".join(tool.send(a.send)) or "(done, no values)")
                return 0
            text, good = report(tool, board)
            print(text)
            return 0 if good else 1
    except RftoolError as err:
        print(f"error: {err}")
        return 1
    except OSError as err:
        print(f"error: cannot talk to {ip}:{port}: {err}")
        return 1
    finally:
        if fake:
            fake.close()


if __name__ == "__main__":
    sys.exit(main())
