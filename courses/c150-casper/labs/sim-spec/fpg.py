#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read an .fpg file, and write one to practise on.

    python3 fpg.py design.fpg                 what is in it: registers, memories, clock, FFT, filter bank
    python3 fpg.py --make build/sim_spec.fpg  the practice file for the simulated spectrometer

An .fpg is text, then the line ?quit, then the compressed configuration data. Two kinds of line
matter: ?register (name, address, size in bytes, both in hex) and ?meta (block, tag, parameter,
value). Fields are separated by tabs, spaces inside a field are written \\_, and a / in a block's
name becomes _ in the register's name. The practice file has the register map of CASPER's published
complex spectrometer for the RFSoC 4x2, without its converters, and no configuration data at all.
"""
from __future__ import annotations

import gzip
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Fpg:
    registers: dict[str, tuple[int, int]] = field(default_factory=dict)      # name: (address, bytes)
    meta: dict[str, dict[str, str]] = field(default_factory=dict)            # block: {"tag": ..., parameter: value}
    payload: bytes = b""

    def tagged(self, tag: str) -> dict[str, dict[str, str]]:
        return {name: m for name, m in self.meta.items() if m.get("tag") == tag}


def parse_fpg(raw: bytes) -> Fpg:
    head, quit_line, payload = raw.partition(b"\n?quit\n")
    lines = head.decode("latin-1").split("\n")
    if lines[0].strip() != "#!/bin/kcpfpg":
        raise ValueError("the first line is not #!/bin/kcpfpg, so this is not an .fpg")
    if not quit_line:
        raise ValueError("no ?quit line: the file was cut short inside its header")
    out = Fpg(payload=payload)
    for line in lines[1:]:
        kind, *rest = line.split("\t")
        rest = [r.replace("\\_", " ") for r in rest]
        if kind == "?register":
            name, address, size = rest
            if name in out.registers:
                raise ValueError(f"two registers called {name}")
            out.registers[name] = (int(address, 16), int(size, 16))
        elif kind == "?meta" and len(rest) >= 3:
            block, tag, key, *value = rest
            out.meta.setdefault(block.replace("/", "_"), {"tag": tag})[key] = " ".join(value)
    return out


# ---- the practice file ----
SNAPS = ("bitfield_snapshot", "bitfield_snapshot1")
REGS = [("acc_cnt", "To"), ("acc_len", "From"), ("adc_chan_sel", "From"), ("bitfield_snapshot/ss/ctrl", "From"),
        ("bitfield_snapshot/ss/status", "To"), ("bitfield_snapshot1/ss/ctrl", "From"), ("bitfield_snapshot1/ss/status", "To"),
        ("cnt_rst", "From"), ("snapshot_ctrl", "From"), ("sync_cnt", "To")]
SYS = [("sys", 0, 32), ("sys_board_id", 0, 4), ("sys_rev", 4, 4), ("sys_rev_rcs", 12, 4), ("sys_scratchpad", 16, 4), ("sys_clkcounter", 20, 4)]
BASE = 0xA0000000


def make_fpg() -> bytes:
    """Largest first, then the registers in alphabetical order: the order CASPER's Python uses."""
    lines, at = ["#!/bin/kcpfpg", "?uploadbin"], BASE
    for name, size in [(f"{s}_ss_bram", 0x40000) for s in SNAPS] + [(f"q{i}", 0x800) for i in range(1, 9)]:
        lines.append(f"?register\t{name}\t0x{at:08x}\t0x{size:x}")
        at += size
    for name, _ in REGS:
        lines.append(f"?register\t{name.replace('/', '_')}\t0x{at:08x}\t0x4")
        at += 4
    at = -(-at // 32) * 32
    lines += [f"?register\t{name}\t0x{at + off:08x}\t0x{size:x}" for name, off, size in SYS]

    def meta(block: str, tag: str, **values) -> None:
        lines.extend("?meta\t" + "\t".join(str(v).replace(" ", "\\_") for v in (block, tag, k, value)) for k, value in values.items())

    meta("RFSoC4x2", "xps:xsg", hw_sys="rfsoc4x2:xczu48dr", clk_src="adc_clk", clk_rate=245.76, pl_clk_rate=122.88)
    for name, way in REGS:
        start = name == "snapshot_ctrl"
        meta(name, "xps:sw_reg", io_dir=f"{way} Processor", init_val=0, names="[start]" if start else "reg",
             bitwidths={"snapshot_ctrl": 1, "adc_chan_sel": 2}.get(name, 32), bin_pts=0, arith_types=2 if start else 0)
    for i in range(1, 9):
        meta(f"q{i}", "xps:bram", arith_type="Unsigned", addr_width=8, data_width=64, data_bin_pt=0)
    for name, label in zip(SNAPS, ("hi", "lo")):
        meta(f"{name}/ss/bram", "xps:bram", arith_type="Unsigned", addr_width=14, data_width=128, data_bin_pt=0)
        meta(name, "casper:bitsnap", io_names=f"[{label}]", io_widths=128, io_bps=0, io_types=1, snap_nsamples=14, snap_data_width=128, snap_value="off")
        meta(f"{name}/ss", "casper:snapshot", storage="bram", nsamples=14, data_width=128, offset="off", circap="off", value="off")
    meta("fft", "casper:fft", fftsize=11, n_inputs=3, input_bit_width=24, coeff_bit_width=18, overflow="Wrap", hardcode_shifts="off")
    meta("pfb_fir", "casper:pfb_fir", pfbsize=11, totaltaps=4, windowtype="hamming", n_inputs=3, bitwidthin=16, bitwidthout=24)
    meta("77777", "77777", system="sim_spec", note="practice file, no configuration data")
    return ("\n".join(lines) + "\n?quit\n").encode("latin-1") + gzip.compress(b"", mtime=0)


def describe(fpg: Fpg) -> str:
    regs, rams = fpg.tagged("xps:sw_reg"), fpg.tagged("xps:bram")
    board = next(iter(fpg.tagged("xps:xsg").values()), {})
    ram_bytes = sum(size for name, (_, size) in fpg.registers.items() if name in rams)
    out = [f"board      {board.get('hw_sys', '?')}, fabric clock {board.get('clk_rate', '?')} MHz from {board.get('pl_clk_rate', '?')} MHz",
           f"registers  {len(regs)}: " + ", ".join(sorted(regs)),
           f"memories   {len(rams)}, {ram_bytes:,} bytes: " + ", ".join(f"{n} {m['data_width']} x 2^{m['addr_width']}" for n, m in sorted(rams.items()))]
    for name, m in fpg.meta.items():
        if m["tag"].startswith(("casper:fft", "casper:pfb")):
            out.append(f"{name:<10} " + ", ".join(f"{k}={m[k]}" for k in
                       ("fftsize", "pfbsize", "n_inputs", "totaltaps", "windowtype", "input_bit_width", "bitwidthout", "overflow", "hardcode_shifts") if k in m))
    return "\n".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--make":
        Path(args[1]).parent.mkdir(parents=True, exist_ok=True)
        Path(args[1]).write_bytes(make_fpg())
        print(f"wrote {args[1]}")
    elif len(args) == 1:
        print(describe(parse_fpg(Path(args[0]).read_bytes())))
    else:
        sys.exit(__doc__)
