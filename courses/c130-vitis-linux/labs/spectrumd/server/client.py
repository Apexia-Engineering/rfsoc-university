#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A client for spectrumd, and the six acceptance tests through the network.

    python3 server/client.py http://localhost:8080                    one line for each spectrum
    python3 server/client.py http://localhost:8080 --accept captures  the acceptance tests

On a board, --accept asks you to connect things and waits for Enter. Needs NumPy.
"""
from __future__ import annotations

import argparse
import http.client
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / "server"), str(LAB.parents[3] / "capstone" / "model")]
import acceptance  # noqa: E402
import spectrum_model as model  # noqa: E402
from protocol import Block  # noqa: E402


class Client:
    def __init__(self, url: str, timeout: float = 30.0):
        u = urlsplit(url)
        self.http = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
        self.info = self.ask("GET", "/api/info")

    def _raw(self, method: str, path: str, body=None) -> tuple[int, bytes]:
        data = None if body is None else json.dumps(body).encode()
        try:
            self.http.request(method, path, data)
            r = self.http.getresponse()
        except (http.client.RemoteDisconnected, ConnectionError):   # the server closed an idle connection
            self.http.close()
            self.http.request(method, path, data)
            r = self.http.getresponse()
        return r.status, r.read()

    def ask(self, method: str, path: str, body=None) -> dict:
        code, data = self._raw(method, path, body)
        answer = json.loads(data)
        if code != 200:
            raise RuntimeError(f"{path}: {answer.get('error', code)}")
        return answer

    def spectrum(self, after: int = 0, settings: int = 0) -> Block:
        code, data = self._raw("GET", f"/api/spectrum?after={after}&settings={settings}")
        if code != 200:
            raise RuntimeError(json.loads(data)["error"])
        return Block.unpack(data)

    def measure(self, avg_log2: int, **settings) -> np.ndarray:
        """Powers from a run that began after these settings were in place."""
        s = self.ask("PUT", "/api/settings", {"avg_log2": avg_log2, **settings})["settings"]
        return np.frombuffer(self.spectrum(settings=s).power, dtype="<u8")


def accept(c: Client, folder: Path, lab_101_dbfs: float | None, spurs: list[float], soak_s: float = 60.0) -> bool:
    """Tests 1 to 6 of the capstone. The judge is capstone/model/acceptance.py, the same for every flow."""
    simulated = c.info["simulated"]

    def connect(text: str, tones) -> None:
        if simulated:
            c.ask("PUT", "/api/input", {"tones": tones})
        else:
            input(f"{text}. Then press Enter. ")
    cap = acceptance.Capture(flow="c130-vitis-linux", source="simulated" if simulated else "board",
                             fs_mhz=c.info["fs_mhz"], nco_mhz=c.info["nco_mhz"])
    cap.identity(int(c.info["id"], 16))
    connect("Loop DAC_A to ADC_A and send 1300 MHz at gain 0.25", [[1300.0, 0.25]])
    level = acceptance.lab_101_level(1300.0, 0.25) if simulated else lab_101_dbfs
    if level is None:
        raise SystemExit("give the level that the 101 module 8 lab reads for this tone: --lab-101-dbfs")
    cap.tone(c.measure(8), level)
    connect("Two tones, 1299.85 and 1300.15 MHz, through a combiner", [[1299.85, 0.125], [1300.15, 0.125]])
    cap.two_tones(c.measure(8), (1299.85, 1300.15))
    connect("Transmitters off, 50 ohm terminator on ADC_A", [])
    cap.floor(c.measure(0), c.measure(8), tuple(spurs))

    c.ask("PUT", "/api/settings", {"avg_log2": 12})
    first = runs = c.ask("POST", "/api/reset")["runs"]
    h, since = c.ask("GET", "/api/health"), time.monotonic()
    while h["run_seconds"] < soak_s:
        time.sleep(0.2)
        h = c.ask("GET", "/api/health")
        if h["runs"] != runs:
            runs, since = h["runs"], time.monotonic()
        elif time.monotonic() - since > 10:
            raise RuntimeError(f"no run finished in 10 s: {h['error'] or 'is anything measuring?'}")
    cap.soak(h["runs"] - first, h["run_seconds"], h["status"])
    cap.save(folder)
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    return all(v.passed for v in verdicts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("url")
    ap.add_argument("--accept", type=Path, metavar="FOLDER", help="run the acceptance tests and keep the data here")
    ap.add_argument("--lab-101-dbfs", type=float, help="what 101 module 8 reads for 1300 MHz at gain 0.25")
    ap.add_argument("--spur", type=float, action="append", default=[], metavar="MHZ", help="a line that you can explain")
    ap.add_argument("-n", type=int, default=10, help="how many spectra to print")
    a = ap.parse_args()
    c = Client(a.url)
    if a.accept:
        return 0 if accept(c, a.accept, a.lab_101_dbfs, a.spur) else 1
    seq = 0
    for _ in range(a.n):
        b = c.spectrum(after=seq)
        s = model.spectrum(np.frombuffer(b.power, dtype="<u8"), b.fs_hz / 1e6, b.nco_hz / 1e6)
        f, level = s.peak()
        print(f"seq {b.seq} (+{b.seq - seq}), {1 << b.avg_log2} averages: peak {f:.3f} MHz, {level:.2f} dBFS, "
              f"STATUS {b.status:04b}{', simulated' if b.simulated else ''}")
        seq = b.seq
    return 0


if __name__ == "__main__":
    sys.exit(main())
