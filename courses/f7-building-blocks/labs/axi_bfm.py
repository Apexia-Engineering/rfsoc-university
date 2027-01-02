# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Small AXI drivers for the F7 labs (modules 8 to 16), written to be read.

    AxiLiteMaster    plays the processor: single reads and writes of registers
    AxiStreamSource  sends beats, with optional gaps
    AxiStreamSink    takes beats, with optional stalls, and checks the source's rules
    AxiWriteMemory   plays a memory on the write channels of an AXI4 master, such as a DMA
    AxiMaster        plays a master: bursts of reads and writes, one or several in flight

Every driver works the way real AXI logic does. It samples all signals on the rising clock edge,
and what it drives changes just after that edge. A transfer happens on an edge where valid and
ready are both 1. Every wait has a limit, so a design that never answers gives a sentence you can
act on instead of a simulation that runs for ever.

In a real project use cocotbext-axi, which does all of this and much more. These are short enough
that you can see exactly what "drive AXI" means, and they need nothing but cocotb.
"""
from __future__ import annotations

import random

from cocotb.triggers import RisingEdge, with_timeout  # noqa: F401  (with_timeout is for the tests)

OKAY, EXOKAY, SLVERR, DECERR = 0, 1, 2, 3
RESP = {0: "OKAY", 1: "EXOKAY", 2: "SLVERR", 3: "DECERR"}


class AxiTimeout(AssertionError):
    """A channel that never completed its handshake."""


def val(sig) -> int:
    """The signal as an integer. Anything with an X, U or Z in it counts as 0."""
    try:
        return int(sig.value)
    except ValueError:
        return 0


class _Port:
    """Finds the signals of one interface by prefix: port.awvalid is dut.<prefix>_awvalid."""

    def __init__(self, dut, prefix: str, clk):
        self._dut, self._prefix, self.clk = dut, prefix, clk

    def __getattr__(self, name: str):
        sig = getattr(self._dut, f"{self._prefix}_{name}")
        setattr(self, name, sig)
        return sig


async def _offer(port, name: str, payload: dict, delay: int, limit: int, what: str) -> int:
    """Put a payload on one channel, hold it until the other side takes it. Returns clocks waited."""
    for _ in range(delay):
        await RisingEdge(port.clk)
    for key, value in payload.items():
        getattr(port, name + key).value = value
    valid, ready = getattr(port, name + "valid"), getattr(port, name + "ready")
    valid.value = 1
    for waited in range(limit):
        await RisingEdge(port.clk)
        if val(ready):
            valid.value = 0
            return waited
    valid.value = 0
    raise AxiTimeout(f"{what}: {name}valid was 1 for {limit} clocks and {name}ready never came")


async def _take(port, name: str, fields: tuple[str, ...], delay: int, limit: int, what: str) -> dict:
    """Wait for valid on one channel, then raise ready after `delay` clocks and take the payload."""
    valid, ready = getattr(port, name + "valid"), getattr(port, name + "ready")
    if delay == 0:
        ready.value = 1
    waited = 0
    seen = 0
    while waited < limit:
        await RisingEdge(port.clk)
        waited += 1
        if not val(valid):
            assert seen == 0, f"{what}: {name}valid dropped before {name}ready, which AXI forbids"
            continue
        if val(ready):
            ready.value = 0
            return {f: val(getattr(port, name + f)) for f in fields}
        seen += 1
        if seen >= delay:
            ready.value = 1
    ready.value = 0
    raise AxiTimeout(f"{what}: {name}valid never came in {limit} clocks")


class AxiLiteMaster:
    """The processor's side of an AXI4-Lite interface."""

    def __init__(self, dut, prefix: str, clk, limit: int = 200):
        import cocotb

        self._start = cocotb.start_soon
        self.p = _Port(dut, prefix, clk)
        self.limit = limit
        for s in ("awvalid", "wvalid", "bready", "arvalid", "rready", "awaddr", "wdata", "wstrb", "araddr"):
            getattr(self.p, s).value = 0

    async def write(self, addr: int, data: int, strb: int = 0xF, aw_delay: int = 0, w_delay: int = 0, b_delay: int = 0) -> int:
        """Write one 32-bit word and return the response. The delays move the channels apart."""
        what = f"write to 0x{addr:X}"
        aw = self._start(_offer(self.p, "aw", {"addr": addr}, aw_delay, self.limit, what))
        w = self._start(_offer(self.p, "w", {"data": data, "strb": strb}, w_delay, self.limit, what))
        b = self._start(_take(self.p, "b", ("resp",), b_delay, self.limit + aw_delay + w_delay, what))
        try:
            await aw
            await w
            return (await b)["resp"]
        finally:
            for t in (aw, w, b):
                if not t.done():
                    t.cancel()

    async def read(self, addr: int, r_delay: int = 0) -> tuple[int, int]:
        """Read one word. Returns (data, response)."""
        what = f"read of 0x{addr:X}"
        await _offer(self.p, "ar", {"addr": addr}, 0, self.limit, what)
        r = await _take(self.p, "r", ("data", "resp"), r_delay, self.limit, what)
        return r["data"], r["resp"]

    async def peek(self, addr: int) -> int:
        """Read a word that must exist."""
        data, resp = await self.read(addr)
        assert resp == OKAY, f"read of 0x{addr:X} answered {RESP[resp]}"
        return data

    async def poke(self, addr: int, data: int) -> None:
        """Write a word that must exist."""
        resp = await self.write(addr, data)
        assert resp == OKAY, f"write to 0x{addr:X} answered {RESP[resp]}"


class AxiStreamSource:
    """Sends beats. `gap` is the chance, each clock, that the source has nothing to send."""

    def __init__(self, dut, prefix: str, clk, seed: int = 1):
        self.p = _Port(dut, prefix, clk)
        self.rng = random.Random(seed)
        self.gap = 0.0
        self.p.tvalid.value = 0
        self.p.tdata.value = 0
        self.p.tlast.value = 0

    async def send(self, beats: list[int], last: bool = True, limit: int = 100_000) -> None:
        """Send `beats` in order. With last=True the final beat carries TLAST."""
        for i, d in enumerate(beats):
            while self.rng.random() < self.gap:
                self.p.tvalid.value = 0
                await RisingEdge(self.p.clk)
            self.p.tdata.value = d
            self.p.tlast.value = int(last and i == len(beats) - 1)
            self.p.tvalid.value = 1
            for _ in range(limit):
                await RisingEdge(self.p.clk)
                if val(self.p.tready):
                    break
            else:
                raise AxiTimeout(f"stream beat {i} was offered for {limit} clocks and tready never came")
        self.p.tvalid.value = 0
        self.p.tlast.value = 0


class AxiStreamSink:
    """Takes beats into .beats as (data, last). `stall` is the chance, each clock, of ready = 0.

    It also checks the rule every source must keep: once TVALID is 1, TVALID and the payload stay
    as they are until the transfer.
    """

    def __init__(self, dut, prefix: str, clk, seed: int = 2):
        import cocotb

        self.p = _Port(dut, prefix, clk)
        self.rng = random.Random(seed)
        self.stall = 0.0
        self.beats: list[tuple[int, int]] = []
        self.p.tready.value = 0
        self.task = cocotb.start_soon(self._run())

    async def _run(self) -> None:
        held = None
        while True:
            await RisingEdge(self.p.clk)
            now = (val(self.p.tdata), val(self.p.tlast)) if val(self.p.tvalid) else None
            if held is not None:
                assert now is not None, "tvalid dropped before the beat was taken"
                assert now == held, f"tdata changed from {held[0]:#x} to {now[0]:#x} while tready was 0"
            if now is not None and val(self.p.tready):
                self.beats.append(now)
                held = None
            else:
                held = now
            self.p.tready.value = int(self.rng.random() >= self.stall)

    async def wait(self, n: int, limit: int = 100_000) -> list[tuple[int, int]]:
        """Wait until n beats have arrived, then return all of them."""
        for _ in range(limit):
            if len(self.beats) >= n:
                return self.beats
            await RisingEdge(self.p.clk)
        raise AxiTimeout(f"only {len(self.beats)} of {n} beats arrived in {limit} clocks")


class AxiWriteMemory:
    """A memory on the write channels of an AXI4 master, with the checks a protocol checker makes.

    size        bytes of memory from address 0. A burst that starts past it gets DECERR
    stall       chance, each clock, that the memory is not ready for data
    latency     clocks from the last beat of a burst to its response
    refuse      addresses, as a range. A burst that starts in it gets SLVERR
    """

    def __init__(self, dut, prefix: str, clk, size: int = 1 << 20, seed: int = 3):
        import cocotb

        self.p, self.rst = _Port(dut, prefix, clk), dut.aresetn
        self.rng = random.Random(seed)
        self.size, self.stall, self.latency = size, 0.0, 4
        self.refuse = range(0)
        self.mem = bytearray(b"\xEE" * size)
        self.bursts: list[tuple[int, int]] = []  # (address, beats) of every burst
        self.beats = 0
        self.edges: list[int] = []  # the clock number of every data beat
        self.clock = 0
        self._aw: list[tuple[int, int]] = []
        self._b: list[tuple[int, int]] = []  # (due clock, response)
        for s in ("awready", "wready", "bvalid", "bresp"):
            getattr(self.p, s).value = 0
        self.bytes = len(self.p.wdata) // 8
        self.task = cocotb.start_soon(self._run())

    async def _run(self) -> None:
        beat, bvalid, held = 0, False, None
        while True:
            await RisingEdge(self.p.clk)
            self.clock += 1
            if not val(self.rst):  # in reset: forget everything, drive nothing
                beat, bvalid, held = 0, False, None
                self._aw.clear()
                self._b.clear()
                for s in ("awready", "wready", "bvalid"):
                    getattr(self.p, s).value = 0
                continue
            if val(self.p.awvalid) and val(self.p.awready):
                addr, beats = val(self.p.awaddr), val(self.p.awlen) + 1
                end = addr + beats * self.bytes - 1
                assert addr // 4096 == end // 4096, (
                    f"burst of {beats} beats at 0x{addr:X} ends at 0x{end:X}: it crosses a 4 KB boundary"
                )
                self.bursts.append((addr, beats))
                self._aw.append((addr, beats))
            offer = None
            if val(self.p.wvalid):
                offer = (val(self.p.wdata), val(self.p.wstrb), val(self.p.wlast))
                assert held is None or held == offer, "wdata changed while wready was 0"
            else:
                assert held is None, "wvalid dropped before the beat was taken"
            held = offer
            if offer and val(self.p.wready):
                held = None
                data, strb, last = offer
                assert self._aw, "write data arrived with no address"
                addr, beats = self._aw[0]
                at = addr + beat * self.bytes
                if at + self.bytes <= self.size:
                    for i in range(self.bytes):
                        if strb >> i & 1:
                            self.mem[at + i] = data >> (8 * i) & 0xFF
                self.edges.append(self.clock)
                self.beats += 1
                beat += 1
                assert last == (beat == beats), f"wlast = {last} on beat {beat} of a {beats}-beat burst at 0x{addr:X}"
                if beat == beats:
                    self._aw.pop(0)
                    beat = 0
                    self._b.append((self.clock + self.latency, DECERR if addr >= self.size else SLVERR if addr in self.refuse else OKAY))
            if bvalid and val(self.p.bready):
                bvalid = False
            if not bvalid and self._b and self.clock >= self._b[0][0]:
                self.p.bresp.value = self._b.pop(0)[1]
                bvalid = True
            self.p.bvalid.value = int(bvalid)
            self.p.awready.value = int(len(self._aw) < 4)
            self.p.wready.value = int(bool(self._aw) and self.rng.random() >= self.stall)


class AxiMaster:
    """A master that reads and writes AXI4 bursts. It can keep several reads in flight."""

    def __init__(self, dut, prefix: str, clk, limit: int = 20_000, write: bool = True, read: bool = True):
        import cocotb

        self._start = cocotb.start_soon
        self.p, self.limit = _Port(dut, prefix, clk), limit
        zero = []
        if write:
            zero += ["awvalid", "awaddr", "awlen", "wvalid", "wdata", "wstrb", "wlast", "bready"]
        if read:
            zero += ["arvalid", "araddr", "arlen", "rready"]
        for s in zero:
            getattr(self.p, s).value = 0
        self.bytes = len(self.p.wdata if write else self.p.rdata) // 8

    async def write(self, addr: int, beats: list[int], strb: int | None = None, w_gap: int = 0) -> int:
        """Write one burst and return its response."""
        what = f"burst write of {len(beats)} beats at 0x{addr:X}"
        full = (1 << self.bytes) - 1
        aw = self._start(_offer(self.p, "aw", {"addr": addr, "len": len(beats) - 1}, 0, self.limit, what))
        b = self._start(_take(self.p, "b", ("resp",), 0, self.limit, what))
        try:
            for i, d in enumerate(beats):
                payload = {"data": d, "strb": full if strb is None else strb, "last": int(i == len(beats) - 1)}
                assert not b.done(), f"{what}: the response came before the last beat"
                await _offer(self.p, "w", payload, w_gap, self.limit, f"{what}, beat {i}")
            await aw
            return (await b)["resp"]
        finally:
            for t in (aw, b):
                if not t.done():
                    t.cancel()

    async def read(self, addr: int, n: int) -> tuple[list[int], int]:
        """Read one burst of n beats. Returns (data, worst response)."""
        (data, resp, _), = await self.read_many([addr], n)
        return data, resp

    async def read_many(self, addrs: list[int], n: int, in_flight: int = 1, stall: float = 0.0) -> list[tuple[list[int], int, int]]:
        """Read a burst of n beats at every address, with up to `in_flight` outstanding.

        Returns one (data, worst response, clock of the last beat) per burst. Clock 0 is the first
        edge on which an address is offered.
        """
        rng = random.Random(4)
        out: list[tuple[list[int], int, int]] = []
        cur: list[int] = []
        worst = sent = taken = 0
        offering = False
        p = self.p
        for clock in range(self.limit + len(addrs) * n * 4):
            if not offering and taken < len(addrs) and sent - len(out) < in_flight:
                p.araddr.value, p.arlen.value, p.arvalid.value = addrs[taken], n - 1, 1
                offering, taken, sent = True, taken + 1, sent + 1
            p.rready.value = int(rng.random() >= stall)
            await RisingEdge(p.clk)
            if offering and val(p.arready):
                offering = False
                p.arvalid.value = 0
            if val(p.rvalid) and val(p.rready):
                cur.append(val(p.rdata))
                worst = max(worst, val(p.rresp))
                last = val(p.rlast)
                assert last == (len(cur) == n), f"rlast = {last} on beat {len(cur)} of a {n}-beat read at 0x{addrs[len(out)]:X}"
                if last:
                    out.append((cur, worst, clock))
                    cur, worst = [], 0
                    if len(out) == len(addrs):
                        p.rready.value = 0
                        return out
        raise AxiTimeout(f"burst read at 0x{addrs[len(out)]:X}: {len(cur)} of {n} beats arrived, then nothing")


async def reset(dut, clocks: int = 5) -> None:
    """Hold aresetn low for a few clocks, then release it just after an edge."""
    dut.aresetn.value = 0
    for _ in range(clocks):
        await RisingEdge(dut.aclk)
    dut.aresetn.value = 1
    await RisingEdge(dut.aclk)
