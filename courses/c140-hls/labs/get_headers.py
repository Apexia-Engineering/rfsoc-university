#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fetch AMD's open ap_int and ap_fixed headers, once, from one pinned commit.

    python3 get_headers.py            download what is missing, print the folder
    python3 get_headers.py --check    only say whether the folder is complete

The files are AMD's (Copyright 2011-2019 Xilinx, Inc.), Apache License 2.0, from
https://github.com/Xilinx/HLS_arbitrary_Precision_Types. They are not stored in this
repository. Each one is checked against a SHA-256 sum before it is used.

They are for simulation with an ordinary C++ compiler. AMD says plainly that they must
not go into a design you synthesize: there, Vitis HLS brings its own headers of the same
names. Two environment variables change where the headers come from:

    AP_TYPES_DIR    a clone of that repository you already have (no download)
    HLS_INCLUDE     the include folder of a Vitis installation (then nothing here is used)
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
import urllib.request
from pathlib import Path

COMMIT = "200a9aecaadf471592558540dc5a88256cbf880f"
URL = f"https://raw.githubusercontent.com/Xilinx/HLS_arbitrary_Precision_Types/{COMMIT}"
DEST = Path(__file__).resolve().parent / "build" / f"ap_types-{COMMIT[:8]}"
FILES = {
    "include/ap_common.h": "d61258f6ebca39dc11492965e6e7a1508499478b6c4ac435cf83cd454738e0a5",
    "include/ap_decl.h": "cf51ec1fed914af4a8a1f4d947b4477aa21f02711856e1dc22efeeb5ef608c48",
    "include/ap_fixed.h": "de5778ab2178ef99c3b68e7b00772c2ddf8f7e827b765a650e864f2d7228e9de",
    "include/ap_fixed_base.h": "09dd402506631f154a6efa38c3d6bdca5904c8d8dd5c747b545f625281936f4a",
    "include/ap_fixed_ref.h": "4cef7266a7567f4564b17986e1237dfe7fc20d8415594e32ba36b461f92b402c",
    "include/ap_fixed_special.h": "c977d09e301cf2f26fe53e91f5ae0bfde03453f6b4ca9ccafd14a7f32ab3b7fb",
    "include/ap_int.h": "9d38b2ac537c20f08646ce516290a42d3f72e08c5aaa84541ed21ba5488e2cd0",
    "include/ap_int_base.h": "2ade108df516f39afc9718d8e044aa7a547f0a7a4cd2e6dbe0ae5dd86d3718c4",
    "include/ap_int_ref.h": "e6bb0e75a6e5c1e0bd84a1ad43c2a4b6bd3beec110f75833487e46e6133b9b96",
    "include/ap_int_special.h": "1c8bd146e88a1a90270a98a05115f470e4145fcf1d6e9de51a4516a5b8253022",
    "include/etc/ap_private.h": "4c37711885f4af70fa425f0a797a1c79198785d970140dc092bdfebef31502d9",
    "LICENSE.TXT": "",  # kept beside the headers; its text is the Apache License
}


def good(path: Path, want: str) -> bool:
    return path.is_file() and (not want or hashlib.sha256(path.read_bytes()).hexdigest() == want)


def complete(folder: Path) -> bool:
    return all(good(folder / name, sha) for name, sha in FILES.items() if sha)


def download(name: str) -> bytes:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{URL}/{name}", timeout=30) as reply:
                return reply.read()
        except OSError as error:
            last = error
            time.sleep(1 + attempt)
    sys.exit(f"could not download {name}: {last}\n"
             "Clone https://github.com/Xilinx/HLS_arbitrary_Precision_Types yourself and set AP_TYPES_DIR to it.")


def folder() -> Path:
    """The folder that holds ap_int.h, downloading it the first time."""
    own = os.environ.get("AP_TYPES_DIR")
    if own:
        if not complete(Path(own)):
            sys.exit(f"AP_TYPES_DIR={own} does not hold the files of commit {COMMIT[:8]}")
        return Path(own) / "include"
    for name, sha in FILES.items():
        target = DEST / name
        if good(target, sha):
            continue
        data = download(name)
        if sha and hashlib.sha256(data).hexdigest() != sha:
            sys.exit(f"{name} is not the file this lab was written against; nothing was saved")
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(f"{target.name}.{os.getpid()}.part")
        part.write_bytes(data)
        part.replace(target)
    return DEST / "include"


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        print("complete" if complete(DEST) else "not downloaded yet")
        sys.exit(0 if complete(DEST) else 1)
    print(folder())
