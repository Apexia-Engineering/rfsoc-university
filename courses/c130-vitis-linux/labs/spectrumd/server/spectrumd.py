#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""spectrumd: the capstone's spectrum analyzer on the network, with nobody at the board.

    python3 server/spectrumd.py                                 simulated, http://localhost:8080
    python3 server/spectrumd.py --board build/libspec.so        on the board

    GET  /                                  the web page
    GET  /api/info                          what this is, as JSON
    GET  /api/spectrum?after=N&settings=S   the newest spectrum newer than N, as a binary block
    GET  /api/health                        runs, sticky bits, the last error, as JSON
    PUT  /api/settings                      {"avg_log2": 8, "nco_mhz": 1228.8} -> {"settings": S}
    POST /api/reset                         clears the sticky bits -> {"runs": N}, finished before that
    PUT  /api/input                         simulated only: {"tones": [[1300, 0.25]]}

Everything here is the standard library. The simulated instrument also needs NumPy. There is no
login and no encryption: bind it to a network you trust. See server/protocol.py for the block.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / "server"), str(LAB / os.environ.get("SRC", "solution"))]
import instrument  # noqa: E402
import protocol  # noqa: E402
from publisher import Publisher  # noqa: E402

PAGES = {"/": ("index.html", "text/html; charset=utf-8"), "/spectrum.js": ("spectrum.js", "text/javascript; charset=utf-8")}
MAX_BODY = 4096


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"               # keeps the connection open between two spectra
    timeout = 30                                # a client that goes silent does not keep a thread for ever
    publisher: Publisher                        # set by serve()
    ident = 0                                   # the ID register, read once before the measuring thread starts

    def _send(self, code: int, kind: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, **fields) -> None:
        self._send(code, "application/json", json.dumps(fields).encode() + b"\n")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= MAX_BODY:
            self.close_connection = True
            raise ValueError("the body is too long")
        data = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("send a JSON object")
        return data

    def _unknown(self, text: str) -> None:
        """404 for a request with a body. Read the body all the same: what stays in the connection would be
        taken for the start of the next request."""
        try:
            self._body()
        except ValueError:
            pass
        self._json(404, error=text)

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        p, inst = self.publisher, self.publisher.instrument
        if url.path in PAGES:
            name, kind = PAGES[url.path]
            self._send(200, kind, (LAB / "web" / name).read_bytes())
        elif url.path == "/api/info":
            self._json(200, name="spectrumd", protocol=protocol.VERSION, id=f"0x{self.ident:08X}", nfft=protocol.NFFT,
                       fs_mhz=inst.fs_hz / 1e6, nco_mhz=inst.nco_hz / 1e6, avg_log2=p.avg_log2, simulated=inst.simulated)
        elif url.path == "/api/health":
            b = p.newest
            self._json(200, runs=p.runs, run_seconds=round(p.run_seconds, 3), status=b.status if b else None,
                       overflow=bool(b and b.status & 4), gap=bool(b and b.status & 8), error=p.error)
        elif url.path == "/api/spectrum":
            query = parse_qs(url.query)
            try:
                after, settings = (int(query.get(k, ["0"])[0]) for k in ("after", "settings"))
            except ValueError:
                return self._json(400, error="after and settings are whole numbers")
            block = p.get(after, settings)
            if block is None:
                return self._json(503, error=p.error or "no spectrum in 10 s")
            self._send(200, "application/octet-stream", block.pack())
        else:
            self._json(404, error="no such page")
        return None

    def _change(self, action) -> None:
        try:
            self._json(200, **action(self._body()))
        except (ValueError, TypeError, KeyError) as e:      # includes instrument.Refused and bad JSON
            self._json(400, error=str(e))

    def do_PUT(self) -> None:
        p, path = self.publisher, urlsplit(self.path).path

        def settings(b: dict) -> dict:
            unknown = set(b) - {"avg_log2", "nco_mhz"}
            if unknown:
                raise ValueError(f"unknown setting: {', '.join(sorted(unknown))}")
            nco = b.get("nco_mhz")
            return {"settings": p.change(b.get("avg_log2"), None if nco is None else float(nco) * 1e6)}
        if path == "/api/settings":
            self._change(settings)
        elif path == "/api/input":
            self._change(lambda b: {"settings": p.change(tones=b["tones"])})
        else:
            self._unknown("no such setting")

    def do_POST(self) -> None:
        if urlsplit(self.path).path == "/api/reset":
            self._change(lambda b: {"runs": self.publisher.reset()})
        else:
            self._unknown("no such action")

    def log_message(self, format, *args) -> None:
        if os.environ.get("SPECTRUMD_LOG"):
            super().log_message(format, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):      # a browser tab was closed
            super().handle_error(request, client_address)


def serve(inst, host: str = "127.0.0.1", port: int = 0, avg_log2: int = 4) -> tuple[Server, Publisher]:
    """Start measuring and serving. Port 0 picks a free one: server.server_address[1]."""
    p = Publisher(inst, avg_log2)
    server = Server((host, port), type("H", (Handler,), {"publisher": p, "ident": inst.identity()}))
    p.start()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", metavar="LIBSPEC.SO", help="use the real core, through this library")
    ap.add_argument("--nco-mhz", type=float, default=1228.8, help="the ADC's NCO, as it was set at start")
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 for every network the board is on")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--avg-log2", type=int, default=4)
    a = ap.parse_args()
    nco = a.nco_mhz * 1e6
    inst = instrument.Board(a.board, nco_hz=nco) if a.board else instrument.Simulated(nco)
    server, p = serve(inst, a.host, a.port, a.avg_log2)
    what = "SIMULATED, from the golden model" if inst.simulated else "the board"
    print(f"spectrumd on http://{a.host}:{server.server_address[1]}  ({what})", flush=True)
    stop = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT):           # systemctl stop sends SIGTERM
        signal.signal(s, lambda *_: stop.set())
    stop.wait()
    server.shutdown()
    p.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
