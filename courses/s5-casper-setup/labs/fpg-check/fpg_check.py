#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Look inside an .fpg before you load it: is it whole, is it for this chip, what built it?

    python3 fpg_check.py my_design.fpg [more.fpg ...]

An .fpg is a text header, the line ?quit, and the gzip-compressed configuration data. Everything
checked here is in the file (or next to it, for the .dtbo), so no board and no CASPER software is
needed. Exit code 1 if any file fails. Standard library only.
"""
from __future__ import annotations

import hashlib
import re
import sys
import zlib
from pathlib import Path

# Chip ID and length of the configuration data, read out of the CASPER project's own prebuilt files.
CHIPS = {
    "xczu48dr": (0x04AA5093, 34_437_356),
    "xczu49dr": (0x04AA8093, 34_437_356),
    "xczu28dr": (0x04A82093, 34_437_356),
    "xczu29dr": (0x04A84093, 34_437_356),
}
EMPTY_DTBO = 72                 # bytes in a device tree overlay with nothing in it


class Report(list):
    def add(self, ok: bool | None, what: str, seen: str) -> None:
        self.append((ok, what, seen))

    @property
    def failed(self) -> bool:
        return any(ok is False for ok, _, _ in self)

    def __str__(self) -> str:
        return "\n".join(f"{ {True: 'ok   ', False: 'FAIL ', None: '     '}[ok]} {what:<10} {seen}" for ok, what, seen in self)


def check(path: Path) -> Report:
    rep, raw = Report(), path.read_bytes()
    head, quit_line, packed = raw.partition(b"?quit\n")
    if not raw.startswith(b"#!/bin/kcpfpg"):
        rep.add(False, "header", f"starts with {raw[:12]!r}, not #!/bin/kcpfpg: this is not an .fpg")
        return rep
    if not quit_line:
        rep.add(False, "header", "no ?quit line: the file stops inside the header")
        return rep
    rows = [ln.split("\t") for ln in head.decode("latin-1").splitlines()]
    meta = [(r[2], r[3], r[4] if len(r) > 4 else "") for r in rows if r[0] == "?meta" and len(r) > 3]
    first = {key: value for _, key, value in reversed(meta)}
    regs = [r[1] for r in rows if r[0] == "?register"]

    board, _, chip = first.get("hw_sys", "").partition(":")
    rep.add("sys_board_id" in regs, "registers", f"{len(regs)}, " + ("with" if "sys_board_id" in regs else "WITHOUT") + " the sys block")
    rep.add(None, "board", f"{board or 'not stated'} ({chip or 'chip not stated'}), fabric {first.get('clk_rate', '?')} MHz "
                           f"from {first.get('pl_clk_rate', '?')} MHz")
    tool = re.search(r"/(20\d\d\.\d)(?:\.\d)?/", first.get("xlSgRoot", "") + "/")
    rep.add(None, "built", f"{first.get('builddate', 'date not stated').replace(chr(92) + '_', ' ')}, with "
                           f"Vivado {tool.group(1) if tool else '(not stated)'}")

    gun = zlib.decompressobj(31)
    try:
        data = gun.decompress(packed)
    except zlib.error as e:
        rep.add(False, "payload", f"is not gzip data ({e})")
        return rep
    if not gun.eof:
        rep.add(False, "payload", f"stops early: {len(data):,} bytes out, no end mark. The copy was cut short")
        return rep
    want_id, want_len = CHIPS.get(chip, (None, None))
    rep.add(len(data) == want_len if want_len else None, "payload",
            f"{len(packed):,} bytes, {len(data):,} unpacked" + (f", expected {want_len:,}" if want_len and want_len != len(data) else ""))
    at = data.find(bytes.fromhex("30018001"), 0, 4096)      # the packet that writes the IDCODE register
    chip_id = int.from_bytes(data[at + 4:at + 8], "big") if at > 0 else None
    rep.add((chip_id & 0x0FFFFFFF) == want_id if want_id and chip_id else (False if want_id else None), "chip ID",
            f"0x{chip_id:08x}" + ("" if not want_id or (chip_id & 0x0FFFFFFF) == want_id else f", a {chip} is 0x{want_id:08x}")
            if chip_id else "none found: this is not configuration data")
    if "md5_bitstream" in first:
        rep.add(hashlib.md5(data).hexdigest() == first["md5_bitstream"], "checksum", "of the payload against the header")

    dtbo = path.with_suffix(".dtbo")
    size = dtbo.stat().st_size if dtbo.exists() else None
    if any(tag == "xps:rfdc" for tag, _, _ in meta):
        rep.add(size is not None and size > EMPTY_DTBO, "dtbo",
                "missing: this design uses the converters and needs it" if size is None else f"{size} bytes, for the converters")
    else:
        rep.add(None, "dtbo", "none next to the .fpg" if size is None else f"{size} bytes" + (", empty, as it should be" if size == EMPTY_DTBO else ""))
    return rep


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    bad = 0
    for name in argv:
        path = Path(name)
        rep = check(path)
        print(f"{path.name}, {path.stat().st_size:,} bytes\n{rep}\n")
        bad += rep.failed
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
