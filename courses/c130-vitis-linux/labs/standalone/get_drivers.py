#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Fetch the AMD driver sources these labs compile on your computer, once, from one pinned commit.

    python3 get_drivers.py            download what is missing, print the folder
    python3 get_drivers.py --check    only say whether the folder is complete

The files are AMD's own (Copyright Xilinx, Inc. and Advanced Micro Devices, Inc.), MIT license, from
https://github.com/Xilinx/embeddedsw. They are not stored in this repository. Each one is checked
against a SHA-256 sum before it is used. Vitis brings the same drivers with it, and uses its own copy
when it builds for the board.

Set EMBEDDEDSW_DIR to a clone of that repository at this commit to download nothing.
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
import urllib.request
from pathlib import Path

COMMIT = "5aebf0defbccabe8ba3b46ed937a045a7059decb"
URL = f"https://raw.githubusercontent.com/Xilinx/embeddedsw/{COMMIT}"
DEST = Path(__file__).resolve().parent.parent / "build" / f"embeddedsw-{COMMIT[:8]}"
FILES = {
    "lib/bsp/standalone/src/common/xil_stdarg.h":
        "7c6ff4f542ff2fc49c9daebb8a868a59f7323a7649f59e1e724fac3c0aa5cfc2",
    "XilinxProcessorIPLib/drivers/gpio/src/xgpio.c":
        "01c975c71dfcbf550cb82f2ed939f0a38f2b2a61e7bd6d6a4e613721ca2197e6",
    "XilinxProcessorIPLib/drivers/gpio/src/xgpio.h":
        "f0f27c7af4485a36900d4cc5f06f230cd6e850f91a2ace5c02f72185ebcd6588",
    "XilinxProcessorIPLib/drivers/gpio/src/xgpio_i.h":
        "a75989ae0a105ef302c6e87f6a005285cd0b78561478969a6fa9cac5040b8798",
    "XilinxProcessorIPLib/drivers/gpio/src/xgpio_l.h":
        "c5aab31c05c060a1ad50c9b78e87d2266326afed8bcb294c879e806789bdea82",
    "XilinxProcessorIPLib/drivers/gpio/src/xgpio_sinit.c":
        "f7127a86b7dff8513d87913ac75d32fc76bcb5494679e79f8c605f7a6d801c54",
    "XilinxProcessorIPLib/drivers/ttcps/src/xttcps.c":
        "df0f4b3b52f6ca995bc28fd1c8300414742535f818d219970e577a10a05f8b96",
    "XilinxProcessorIPLib/drivers/ttcps/src/xttcps.h":
        "5bcf76dcb7b275db243b1d35d9f6ed2a8c1a010b16195f80ccb4d6947f82cf49",
    "XilinxProcessorIPLib/drivers/ttcps/src/xttcps_hw.h":
        "eff7e2dd596acc62f19fa6b501e268f9b4f6e52cca030a0ae36aaffa018f1a13",
    "XilinxProcessorIPLib/drivers/ttcps/src/xttcps_options.c":
        "b0d22e5d686529861b402f1b2c851dfb871efe66231d5be969b82bb8f474285a",
    "XilinxProcessorIPLib/drivers/ttcps/src/xttcps_sinit.c":
        "c5a9f34947e748854a847b2f2467a03c24939585dd01ab42077d296cbee6d05f",
    "XilinxProcessorIPLib/drivers/uartps/src/xuartps.c":
        "b02a86b2414e11d0e75f16a490df73f3aa7526bc58c122f1d003a876d1a359cf",
    "XilinxProcessorIPLib/drivers/uartps/src/xuartps.h":
        "679f8eee5a1e436bbae44ccb75b69f2f91c98121e0b3c3fb1844df3bca488864",
    "XilinxProcessorIPLib/drivers/uartps/src/xuartps_hw.h":
        "ddcbf37fd4ab47d8d1a2e2e0b6cae99ea3fe472d2a4b27d4b7616e83edca063b",
    "XilinxProcessorIPLib/drivers/uartps/src/xuartps_hw.c":
        "d39caadd295604b2f21846a37f117ab27b2adf8f61a17860fd25b107212dc7bf",
    "XilinxProcessorIPLib/drivers/uartps/src/xuartps_sinit.c":
        "263681688c2f7427a7442bf5ac9b16598896da14652ca6fedd1571e043bb43d8",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma.c":
        "91a812e3696dea17de3d91acac9da54bdfd1d82bfd58ebe86f4e559b6e0e0e9d",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma.h":
        "a3bf21c489aaa7007c2af2cf48aabbf2ec3909943a99c83be92e7a15d8f7ba38",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_hw.h":
        "7ffd71ebacc26ef8b41ea660b9de0b42d781e84200d905fa8158b379cbdc2c3e",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_bd.c":
        "f4a8e941c22542a8497b7ff2d82def7adf52ede21b96381b37241a5ba1167e52",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_bd.h":
        "112335af2520665f78485bf47b86764a432c3493c1c82fe1659bace7a21b685e",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_bdring.c":
        "bbd5fc3c46d88293914f6cf361c313889004e2252f6108b33c4da9fb23b4b440",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_bdring.h":
        "a7937cb837815b67c85eb7327292b90d26385424850ab99c3253eefc96b1ef8a",
    "XilinxProcessorIPLib/drivers/axidma/src/xaxidma_sinit.c":
        "d0cf009e2935f991b0f2eaf70727ce029a0f5fcfd5c365d3fd7fe66250e8110c",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc.c":
        "4638bebe584235bf920d7323c8f38123f61456719c20d1210fb8011cbba65e4a",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc.h":
        "fe4def01e8ac0bd52a64511da0912da930ad82438e13e786402ae520fc6fd7bf",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_hw.h":
        "5e6342876741ac172ac16dd7b2fdb9c885492be75afa78dbf99c2c78b63c5b26",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_mixer.c":
        "c56062829d8cb10596dd9986d72cd5b337c3c77cface2baeae62dff2b91864ad",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_clock.c":
        "84283f1ec78a7436d268c7fe0631f11e34c6ef7cf3bfc0e4301171ef1ea3cf4b",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_ap.c":
        "c100e7a8a157c00a401def4a8073d9e209552098f4206c4e3cfdd5764caeaadd",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_dp.c":
        "a07f3f16c76c422de74aeb4e3a916497ddcd474e62c06e18330b0ab7f815c11c",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_mb.c":
        "4b470b3a2910a9f09e28628fc1edb14b6a52b498bb7d66b0dfb4a69ce5cc3269",
    "XilinxProcessorIPLib/drivers/rfdc/src/xrfdc_sinit.c":
        "f83a40137e6e662a8a63d3b57e11f81d136e316c8ac2604488e653cbeadbf9cd",
    "lib/bsp/standalone/src/common/xil_types.h":
        "9da0109c2ed036b10f8e6156abbff651dc4224693b47d53ecab9114f9880561e",
    "lib/bsp/standalone/src/common/xstatus.h":
        "a0e60a09d62b7a4b2d4aa1026394433baf23e4d83a1b25692b38e639458addf7",
    "lib/bsp/standalone/src/common/xil_assert.h":
        "fcb31502588e841cb686cb75dc0cb6a0c981473fd980d5ce044bdb963b684be7",
    "lib/bsp/standalone/src/common/xil_printf.c":
        "93299b5611d0d64435b2d33cc25c7586fa3185b78f01d6debaab0cc0a5bb9bb1",
    "lib/bsp/standalone/src/common/xil_printf.h":
        "b8fffafda3537c6d950d4e8f50fdf09b1b01045d9e386b2bf469ae2640ec01ca",
    "lib/sw_services/xiltimer/src/xiltimer.c":
        "429990e8f644e0a3b1b1616815cec7c10687bbddfaa459ec74c6fcf4cfbd6a0a",
    "lib/sw_services/xiltimer/src/xiltimer.h":
        "1d0c05077c0588a84ae6af597dee139704d99288f1d6964383df2873a474ec1e",
    "lib/sw_services/xiltimer/src/core/default_timer/globaltimer_sleep.c":
        "500f33d9358d1817906b339fd25568b683050ba1b646d2a76f5f93932e4bee77",
    "lib/sw_services/xiltimer/src/core/default_timer/cortexr5_sleep.c":
        "3303d1f41c1fc39c46cc3a063b050903fe4cdbbee0557490a3062319d9d7aa44",
}


def good(path: Path, want: str) -> bool:
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == want


def complete(folder: Path) -> bool:
    return all(good(folder / name, sha) for name, sha in FILES.items())


def download(name: str) -> bytes:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{URL}/{name}", timeout=30) as reply:
                return reply.read()
        except OSError as error:
            last = error
            time.sleep(1 + attempt)
    sys.exit(f"could not download {name}: {last}\n"
             "Clone https://github.com/Xilinx/embeddedsw yourself and set EMBEDDEDSW_DIR to it.")


def folder() -> Path:
    """The folder that holds XilinxProcessorIPLib and lib, downloading it the first time."""
    own = os.environ.get("EMBEDDEDSW_DIR")
    if own:
        if not complete(Path(own)):
            sys.exit(f"EMBEDDEDSW_DIR={own} does not hold the files of commit {COMMIT[:8]}")
        return Path(own)
    for name, sha in FILES.items():
        target = DEST / name
        if good(target, sha):
            continue
        data = download(name)
        if hashlib.sha256(data).hexdigest() != sha:
            sys.exit(f"{name} is not the file this lab was written against; nothing was saved")
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(f"{target.name}.{os.getpid()}.part")
        part.write_bytes(data)
        part.replace(target)
    return DEST


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        print("complete" if complete(DEST) else "not downloaded yet")
        sys.exit(0 if complete(DEST) else 1)
    print(folder())
