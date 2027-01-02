# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The publisher on a fake instrument, then the whole server through its socket."""
from __future__ import annotations

import ctypes
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
SRC = os.environ.get("SRC", "solution")
CAPSTONE = LAB.parents[3] / "capstone"
UIO = LAB.parent / "uio"
sys.path[:0] = [str(LAB / "server"), str(LAB / SRC), str(CAPSTONE / "model"), str(UIO / "fake")]
import client  # noqa: E402
import instrument  # noqa: E402
import spectrumd  # noqa: E402
from protocol import Block  # noqa: E402
from publisher import Publisher  # noqa: E402


class Fake:
    """Answers with its own settings, and remembers if two threads ever used it at once."""
    simulated, fs_hz, nco_hz = True, 307.2e6, 1228.8e6

    def __init__(self, run_ms: float = 5.0):
        self.run_ms, self.inside, self.clash, self.fail, self.calls = run_ms, 0, False, False, 0
        self.go: threading.Semaphore | None = None      # if set, each run waits for a release()

    def identity(self):
        self.clash |= self.inside > 0
        return 0x53504543

    def run(self, k):
        self.inside += 1
        self.calls += 1
        self.clash |= self.inside > 1
        try:
            if self.go:
                self.go.acquire(timeout=3)
            time.sleep(self.run_ms / 1000)
            if self.fail:
                raise OSError(110, "Connection timed out")
            return np.full(4096, int(self.nco_hz) + k, dtype="<u8").tobytes(), 2
        finally:
            self.inside -= 1

    def retune(self, nco_hz):
        self.clash |= self.inside > 0
        time.sleep(0.001)
        self.nco_hz = nco_hz

    def connect(self, tones):
        pass

    def reset(self):
        self.clash |= self.inside > 0


@pytest.fixture
def made():
    running = []

    def make(inst, **k):
        p = Publisher(inst, **k)
        p.start()
        running.append(p)
        return p
    yield make
    for p in running:
        p.stop()


def told(block: Block) -> int:
    return int(np.frombuffer(block.power, dtype="<u8")[0])


def test_it_measures_whether_anybody_listens_or_not(made):
    inst = Fake()
    made(inst)
    time.sleep(0.5)
    assert inst.calls > 5


def test_many_readers_never_meet_in_the_hardware(made):
    inst = Fake()
    p = made(inst)
    seen: list[list[int]] = [[] for _ in range(6)]

    def read(mine):
        seq = 0
        for _ in range(8):
            b = p.get(after=seq)
            assert b.seq > seq
            seq = b.seq
            mine.append(seq)
    threads = [threading.Thread(target=read, args=(s,)) for s in seen]
    for t in threads:
        t.start()
    for n in range(8):
        p.change(nco_hz=1.0e9 + n)
    p.reset()
    for t in threads:
        t.join()
    assert not inst.clash, "two threads used the instrument at the same time"
    assert all(len(s) == 8 for s in seen)


def test_one_result_wakes_every_reader(made):
    """With 65536 averages the next result is nearly a second away. Nobody should have to wait for it."""
    inst = Fake()
    inst.go = threading.Semaphore(0)
    p = made(inst)
    seen: list[int] = []
    threads = [threading.Thread(target=lambda: seen.append(p.get(timeout=5).seq), daemon=True) for _ in range(6)]
    for t in threads:
        t.start()
    time.sleep(0.3)                                 # now all six are waiting
    inst.go.release()                               # exactly one run
    end = time.monotonic() + 1.5
    for t in threads:
        t.join(max(0.0, end - time.monotonic()))
    got = list(seen)
    gate, inst.go = inst.go, None
    gate.release()
    assert got == [1] * 6, f"one result, six readers waiting, and {len(got)} got it"


def test_a_slow_reader_gets_the_newest_and_can_see_what_it_missed(made):
    p = made(Fake())
    first = p.get()
    time.sleep(0.3)
    later = p.get(after=first.seq)
    assert later.seq > first.seq + 5, "an old spectrum out of a queue, or the instrument waited for the reader"


def test_a_spectrum_after_a_change_was_measured_after_it(made):
    p = made(Fake(run_ms=20))
    for n in range(1, 8):
        k = n % 5
        s = p.change(avg_log2=k, nco_hz=1.0e9 + 1000 * n)
        b = p.get(settings=s)
        assert (b.avg_log2, b.nco_hz, told(b)) == (k, 1.0e9 + 1000 * n, int(1.0e9) + 1000 * n + k)


def test_an_instrument_that_fails_is_reported_and_comes_back(made):
    inst = Fake()
    p = made(inst)
    assert p.get() is not None
    inst.fail = True
    time.sleep(0.3)
    seq = p.runs
    assert p.get(after=seq + 1, timeout=0.3) is None and "timed out" in p.error
    inst.fail = False
    assert p.get(after=seq, timeout=5) is not None and p.error is None


@pytest.mark.parametrize("k", [-1, 17, 2.5, "8", True])
def test_settings_that_make_no_sense(made, k):
    p = made(Fake())
    with pytest.raises(ValueError):
        p.change(avg_log2=k)
    assert p.avg_log2 == 4


# -------------------------------------------------------------------------- the server
@pytest.fixture
def server():
    s, p = spectrumd.serve(instrument.Simulated())
    yield s.server_address[1]
    s.shutdown()
    s.server_close()
    p.stop()


def test_bad_requests_get_an_answer_and_not_a_crash(server):
    h = http.client.HTTPConnection("127.0.0.1", server, timeout=20)

    def code(method, path, body=None):
        h.request(method, path, body)
        r = h.getresponse()
        data = r.read()
        return r.status, data
    assert code("GET", "/")[0] == 200 and code("GET", "/spectrum.js")[0] == 200
    assert code("GET", "/../../../etc/passwd")[0] == 404
    for body in ('{"avg_log2": 99}', '{"avg_log2": "x"}', "[1]", "{nonsense", '{"volume": 11}', '{"nco_mhz": 9000}'):
        status, answer = code("PUT", "/api/settings", body)
        assert status == 400 and json.loads(answer)["error"], body
    assert code("GET", "/api/spectrum?after=abc")[0] == 400
    assert code("PUT", "/api/settings", '{"avg_log2": 3}')[0] == 200


def test_a_request_that_is_refused_leaves_nothing_behind(server):
    """The body of a request to a wrong address, left unread, would be taken for the start of the next request."""
    h = http.client.HTTPConnection("127.0.0.1", server, timeout=20)
    for method in ("PUT", "POST"):
        h.request(method, "/api/nope", '{"avg_log2": 3}')
        r = h.getresponse()
        assert r.status == 404 and r.read()
        h.request("GET", "/api/info")
        r = h.getresponse()
        assert r.status == 200 and json.loads(r.read())["nfft"] == 4096


def test_no_request_touches_the_instrument():
    """Only the measuring thread may. A question about the ID gets the one that was read at the start."""
    inst = Fake(run_ms=30)
    s, p = spectrumd.serve(inst)
    c = client.Client(f"http://127.0.0.1:{s.server_address[1]}")
    for _ in range(20):
        assert c.ask("GET", "/api/info")["id"] == "0x53504543"
        c.ask("GET", "/api/health")
    s.shutdown()
    s.server_close()
    p.stop()
    assert not inst.clash, "a request read a register while the measuring thread used the core"


def test_a_client_that_hangs_up_does_not_matter(server):
    for _ in range(5):
        s = socket.create_connection(("127.0.0.1", server))
        s.sendall(b"GET /api/spectrum?after=999999 HTTP/1.1\r\nHost: x\r\n\r\n")
        s.close()
    assert client.Client(f"http://127.0.0.1:{server}").spectrum().seq > 0


def test_the_six_acceptance_tests(server, tmp_path, capsys):
    assert client.accept(client.Client(f"http://127.0.0.1:{server}"), tmp_path / "captures", None, []), capsys.readouterr().out
    assert "6 of 6 passed" in capsys.readouterr().out


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_web_page_decodes_what_python_decodes(server, tmp_path):
    import spectrum_model as model
    b = client.Client(f"http://127.0.0.1:{server}").spectrum()
    (tmp_path / "block.bin").write_bytes(b.pack())
    (tmp_path / "t.mjs").write_text(
        f"import {{decode, columns}} from {json.dumps((LAB / 'web/spectrum.js').as_uri())};\n"
        "import {readFileSync} from 'node:fs';\n"
        "const f = readFileSync(process.argv[2]); const s = decode(f.buffer.slice(f.byteOffset, f.byteOffset + f.length));\n"
        "console.log(JSON.stringify({seq: s.seq, peak: s.peak, mhz: [...s.mhz], dbfs: [...s.dbfs], top: Math.max(...columns(s.dbfs, 700))}));\n")
    (tmp_path / "package.json").write_text('{"type": "module"}')
    shutil.copy(LAB / "web/spectrum.js", tmp_path / "spectrum.mjs")
    (tmp_path / "t.mjs").write_text((tmp_path / "t.mjs").read_text().replace((LAB / "web/spectrum.js").as_uri(), "./spectrum.mjs"))
    js = json.loads(subprocess.run(["node", "t.mjs", "block.bin"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    want = model.spectrum(np.frombuffer(b.power, dtype="<u8"))
    assert js["seq"] == b.seq and js["peak"] == int(np.argmax(want.dbfs))
    assert np.allclose(js["mhz"], want.mhz, atol=1e-6)
    assert np.allclose(js["dbfs"], want.dbfs, atol=0.001), "the window's gain of 0.99998 is worth 0.0001 dB"
    assert js["top"] == max(js["dbfs"])


def test_what_is_installed_on_a_board_stands_alone(tmp_path):
    """No repository around it, and no NumPy: what is missing shows here and not on the board."""
    subprocess.run(["make", "-s", "install", f"DESTDIR={tmp_path}"], cwd=LAB, check=True)
    (tmp_path / "no/numpy").mkdir(parents=True)
    (tmp_path / "no/numpy/__init__.py").write_text("raise ImportError('no NumPy on this board')\n")
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "no"), "SRC": "solution"}
    r = subprocess.run([sys.executable, "server/spectrumd.py", "--board", "./libspec.so"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "No such device" in r.stderr, r.stderr       # as far as it can get without the core


def test_the_board_side_with_the_c_driver(tmp_path):
    """instrument.Board on the C driver of module 9, and that on a core made of a file and a socket."""
    from core import FakeCore
    lib = LAB / "build" / "libspec.so"
    lib.parent.mkdir(exist_ok=True)
    subprocess.run(["make", "-s", "libspec"], cwd=LAB, check=True)
    want = np.arange(4096, dtype=np.uint64) << np.uint64(40)
    core = FakeCore(tmp_path, [want], run_ms=5)
    b = instrument.Board.__new__(instrument.Board)          # the constructor looks for /dev/uioN
    b.lib, b.spec, b.nco_hz, b.fs_hz = ctypes.CDLL(str(lib)), b._Spec(), 1228.8e6, 307.2e6
    b.power = (ctypes.c_uint64 * 4096)()
    try:
        b._check(b.lib.spec_attach(ctypes.byref(b.spec), core.reg_fd, core.irq_fd.fileno(), ctypes.c_size_t(0x10000)))
        s, p = spectrumd.serve(b)
        c = client.Client(f"http://127.0.0.1:{s.server_address[1]}")
        assert c.info["id"] == "0x53504543" and c.info["simulated"] is False
        assert (np.frombuffer(c.spectrum().power, dtype="<u8") == want).all()
        with pytest.raises(RuntimeError, match="NCO is set when the board starts"):
            c.measure(4, nco_mhz=1000)
        s.shutdown()
        s.server_close()
        p.stop()
    finally:
        core.close()
