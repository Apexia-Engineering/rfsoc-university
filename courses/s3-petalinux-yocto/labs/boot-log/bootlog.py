#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a Zynq UltraScale+ boot log the way an experienced engineer does.

    python3 bootlog.py logs/good.txt

Three questions, in order: how far did it get, what stopped it, and which of the frightening
messages can you ignore.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# What each stage prints first, and where to look if it is the last thing you see.
STAGES = [
    ("FSBL", r"First Stage Boot Loader",
     "The FSBL ran, so the card, BOOT.BIN and the serial port work, and the DDR passed its training, "
     "which comes before this line. Next it loads the other partitions: suspect one that is missing "
     "or damaged, then the DDR settings."),
    ("PMU firmware", r"^PMU Firmware|PMU_ROM Version",
     "The power manager is running. TF-A comes next: check bl31.elf is in BOOT.BIN."),
    ("TF-A", r"NOTICE:\s+BL31",
     "TF-A ran and never reached U-Boot. Check u-boot.elf is in BOOT.BIN and that PMU firmware is "
     "running: both are used in the next few milliseconds."),
    ("U-Boot", r"^U-Boot 20\d\d",
     "U-Boot ran and never started Linux. Stop it with a key and look for the kernel: ls mmc 0:1."),
    ("kernel", r"Booting Linux on physical CPU",
     "The kernel started. The last lines say which driver it was in, or why it panicked."),
    ("init", r"Run \S+ as init process",
     "The kernel found a root file system and started init. What follows is user space, so a "
     "silence now is usually the console, not a crash."),
    ("user space", r"login:|^init: |systemd\[1\]: ",
     "Linux is up."),
]

# (pattern, why) for lines that stop you, and for lines that look bad and are not.
SERIOUS = [
    (r"Kernel panic - not syncing: VFS", "No root file system: root= is wrong, the card's second partition is "
                                         "empty, or the driver for it is missing."),
    (r"Kernel panic", "The kernel gave up. Read the line itself, then the lines just above it."),
    (r"Cannot open root device", "The disk named in root= does not exist. The list that follows is what does."),
    (r"unable to open an initial console", "User space has no console, so init runs in silence."),
    (r"PMUFW is not found|Platform Management API version error", "No PMU firmware is running. Put it in BOOT.BIN."),
    (r"No working init found", "The root file system mounted and has no init in it: usually never unpacked."),
    (r"Wrong Image Format|can't get kernel image", "U-Boot looked for the kernel in the wrong place."),
    (r"deferred probe pending", "A driver still waits for a clock, a supply or a pin. Serious only if it is a "
                                "device you need: find the address in your device tree."),
]
HARMLESS = [
    (r"bootconsole .* disabled", "The early console hands over to the real one. Good news, in fact."),
    (r"KASLR disabled due to lack of seed", "No random seed from the firmware. Security, not function."),
    (r"efi: UEFI not found|DMI not present|ACPI: Interpreter disabled|PnP ACPI: disabled|colour dummy device",
     "PC features this board does not have."),
    (r"Unable to use mmc .*\.\.\.", "U-Boot found no saved settings on the card and uses its defaults."),
    (r"using random MAC address", "Nothing stored a MAC address. Harmless, and DHCP gives a new IP each boot."),
    (r"evm: .*\(disabled\)|Yama: disabled|audit: .*\(disabled\)", "Optional security features, off."),
    (r"GPT:.*Alt|GPT:\d+ !=", "The image is smaller than the card. It goes away once the root partition has grown."),
    (r"Fixed dependency cycle|CPUidle PSCI|psci-cpuidle", "Power saving and start-up order. The system runs without it."),
    (r"nwl-pcie .*(timeout|failed)", "No PCIe card or link. Ignore it unless you use PCIe."),
    (r"invalidation policy|Unknown kernel command line|Kernel command line|Kernel Offset: disabled|not syncing. *\\]--",
     "Information only."),
]
# Words that catch a beginner's eye. Only lines with one of these are sorted at all.
WORRYING = (r"(?i)\b(error|fail(ed|ure)?|warning|unable|cannot|can't|invalid(ation)?|timeout|panic|pending|disabled"
            r"|missing|unknown|not (found|present)|no working|dummy|random|cycle|wrong)\b|^\S*\s*GPT:")


def stage_reached(lines: list[str]) -> int:
    """Index of the last stage seen, or -1 for a log with nothing we know in it."""
    hits = [i for i, (_, pattern, _) in enumerate(STAGES) if any(re.search(pattern, ln) for ln in lines)]
    return max(hits, default=-1)


def sort_lines(lines: list[str]) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {"serious": [], "harmless": [], "unknown": []}
    for ln in lines:
        if not re.search(WORRYING, ln):
            continue
        for kind, table in (("serious", SERIOUS), ("harmless", HARMLESS)):
            why = next((w for p, w in table if re.search(p, ln)), None)
            if why:
                out[kind].append((ln, why))
                break
        else:
            out["unknown"].append((ln, "Not in the tables. Look it up."))
    return out


def report(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    n, kinds = stage_reached(lines), sort_lines(lines)
    if n < 0:
        printable = sum(c.isprintable() for c in text) / max(1, len(text))
        if not text:
            return ("NOTHING: no byte arrived. Wrong port, no power, the board never found BOOT.BIN, or the FSBL "
                    "is stuck in the DDR training that it does before it prints.")
        return ("GARBAGE: bytes arrive and do not make words. Wrong baud rate." if printable < 0.9
                else "No boot stage found in this text.")
    out = [f"reached: {STAGES[n][0]}  ({', '.join(s[0] for s in STAGES[:n + 1] if any(re.search(s[1], x) for x in lines))})",
           f"  {STAGES[n][2]}"]
    for kind in ("serious", "unknown", "harmless"):
        seen = {}
        for ln, why in kinds[kind]:
            seen.setdefault(why, []).append(ln)
        out.append(f"{kind}: {len(kinds[kind])}")
        for why, where in list(seen.items())[:12]:
            out.append(f"  {re.sub(r'^.{0,16}] ', '', where[0])[:88]}{f'  (and {len(where) - 1} more)' if len(where) > 1 else ''}")
            out.append(f"      {why}")
    return "\n".join(out)


if __name__ == "__main__":
    print(report(Path(sys.argv[1]).read_text(errors="replace")))
