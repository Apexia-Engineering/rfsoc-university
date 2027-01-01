#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count which skills public job postings ask for. Makes skills.json, which "What matters for a job" shows.

    python count_postings.py boards.txt [list-of-postings.json]

boards.txt has one public job board per line: `greenhouse NAME`, `lever NAME` or `ashby NAME`. These
three services publish their customers' open jobs as JSON, for anyone to read. The list of boards
and the list of postings are not in the repository, because the page is about skills and not about
employers. Keep the second argument if you want to check a count by hand.

A posting counts once for a skill, however often it names it. A word counts even when the text says
"nice to have". Each employer gives at most CAP postings per role, in an order set by a hash of the
posting's id, so nobody picks them.
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import html
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

CAP = 4
ROLES = [  # the first that matches the title wins
    ("fpga", r"\b(fpga|rtl|digital design|rfsoc)\b"),
    ("dsp", r"\b(dsp|signal processing|sdr|software.defined radio)\b"),
    ("rf", r"\b(rf systems?|rf engineer|associate rf|rf)\b"),
    ("embedded", r"\b(firmware|embedded)\b"),
]
NOT = r"\b(recruit\w*|sales|technician|manager|director|account|counsel|program|supply|buyer|head)\b"
JUNIOR = r"\b(intern|internship|graduate|early career|entry level|associate|student|werkstudent|summer|winter|co-?op)\b"
C = r"(?<![A-Za-z0-9+#-])C(?![A-Za-z+#'’.-]|\+\+)"
SKILLS = [  # name, pattern, True when capitals matter
    ("Verilog or SystemVerilog", r"verilog", False),
    ("VHDL", r"vhdl", False),
    ("Any HDL", r"verilog|vhdl|\brtl\b|\bhdls?\b|hardware description", False),
    ("Simulation or verification", r"simulat|test ?-?bench|verification", False),
    ("UVM", r"\buvm\b", False),
    ("cocotb", r"cocotb", False),
    ("Timing closure or timing analysis", r"timing (closure|analysis|constraint|clos|require|report)|(close|closing|meet|achieve|achieving) timing|static timing|\bSTA\b", False),
    ("Clock domain crossing", r"clock[- ]domain|\bCDC\b", False),
    ("AMD (Xilinx) parts or tools", r"xilinx|vivado|vitis|ultrascale|zynq|versal|\bamd\b|petalinux", False),
    ("Intel (Altera), Microchip or Lattice", r"quartus|altera|stratix|agilex|microchip|microsemi|libero|polarfire|lattice", False),
    ("Zynq, RFSoC or another SoC FPGA", r"zynq|mpsoc|rf-?\s?soc|versal|soc fpga|fpga soc|\bfpga/soc", False),
    ("RFSoC by name", r"rf-?\s?soc", False),
    ("AXI", r"\baxi\b|\bamba\b|axi4", False),
    ("Fast serial links: PCIe, Ethernet, SerDes", r"pcie|pci express|ethernet|serdes|jesd|aurora|transceiver|\b\d+ ?GbE", False),
    ("DDR or other external memory", r"\bddr\d?\b|\bhbm\b|lpddr", False),
    ("HLS", r"\bhls\b|high[- ]level synthesis", False),
    ("Python", r"python", False),
    ("C or C++", r"C\+\+|" + C, True),
    ("Rust", r"\bRust\b", True),
    ("Tcl", r"\btcl\b", False),
    ("MATLAB or Simulink", r"matlab|simulink", False),
    ("Git or version control", r"\bgit\b|(version|source|revision) control|github|gitlab", False),
    ("Automated builds or tests", r"continuous integration|\bCI\b|CI/CD|automated (build|test|regression)|regression", False),
    ("Linux", r"linux", False),
    ("Lab instruments", r"oscilloscope|logic analy[sz]er|spectrum analy[sz]er|signal (and spectrum )?generator|lab equipment|test equipment|network analy[sz]er|\bVNAs?\b|\bILA\b|chipscope|in the lab\b|lab debug", False),
    ("Board bring-up", r"bring[- ]?up", False),
    ("Reading schematics", r"schematic", False),
    ("Signal processing", r"signal processing|\bdsp\b", False),
    ("Filters, FFTs or spectral analysis", r"\bfilter|\bffts?\b|fourier|channeli[sz]er|polyphase|spectral", False),
    ("Fixed point", r"fixed[- ]point", False),
    ("Modulation, modems or the physical layer", r"modulat|modem|ofdm|\bqam\b|\bpsk\b|forward error|\bfec\b|\bphy\b|physical layer", False),
    ("Data converters", r"\badcs?\b|\bdacs?\b|data converter|analog-to-digital|digital-to-analog", False),
    ("RF", r"\bRF\b|[Rr]adio [Ff]requency", True),
    ("Link budgets, noise figure or linearity", r"link budget|noise figure|cascade|gain chain|dynamic range|phase noise|\bIP3\b|linearity", False),
    ("SPI, I2C or UART", r"\bspi\b|\bi2c\b|\buart\b|i²c", False),
    ("RTOS or bare metal", r"rtos|bare[- ]?metal|real[- ]time operating|zephyr|vxworks", False),
    ("Drivers or the kernel", r"device driver|kernel|driver development|\bdrivers\b|board support package|\bbsp\b|device tree", False),
    ("Yocto, Buildroot or PetaLinux", r"yocto|buildroot|petalinux", False),
    ("Arm processors", r"\bARM\b|\bArm\b|[Cc]ortex", True),
    ("Writing or speaking clearly", r"communication skills|(written|verbal|oral) |communicate (effective|clear|complex|tech)|documentation|technical writing|clearly communicate", False),
    ("A degree", r"bachelor|\bB\.?S\.?c?\b|master'?s|\bPh\.?D|degree", False),
    ("Citizenship or export-control condition", r"\bitar\b|u\.?s\.? person|u\.?s\.? citizen|clearance|export control|citizen", False),
]


def get(url):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
                return json.load(r)
        except OSError:
            continue
    return None


def strip(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or ""))))


def board(kind, name):
    """Every open job on a board: title, address, id and a function that returns the text."""
    if kind == "greenhouse":
        root = f"https://boards-api.greenhouse.io/v1/boards/{name}/jobs"
        return [(j["title"], j["absolute_url"], j["id"], lambda i=j["id"]: (get(f"{root}/{i}") or {}).get("content", "")) for j in (get(root) or {}).get("jobs", [])]
    if kind == "lever":
        jobs = get(f"https://api.lever.co/v0/postings/{name}?mode=json") or []
        return [(j["text"], j["hostedUrl"], j["id"], lambda j=j: j.get("description", "") + " ".join(x["text"] + " " + x["content"] for x in j.get("lists", [])) + j.get("additional", "")) for j in jobs]
    if kind == "ashby":
        return [(j["title"], j["jobUrl"], j["id"], lambda j=j: j.get("descriptionHtml", "")) for j in (get(f"https://api.ashbyhq.com/posting-api/job-board/{name}") or {}).get("jobs", [])]
    raise SystemExit(f"unknown board type {kind}")


def role(title):
    if re.search(NOT, title, re.I):
        return None
    return next((r for r, p in ROLES if re.search(p, title, re.I)), None)


def main():
    boards = [line.split()[:2] for line in Path(sys.argv[1]).read_text().splitlines() if line.strip() and not line.startswith("#")]
    jobs, seen = [], set()
    with cf.ThreadPoolExecutor(8) as ex:
        for (kind, name), found in zip(boards, ex.map(lambda b: board(*b), boards)):
            for title, url, jid, text in found:
                key = (name, re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", title)).strip().lower())
                if role(title) and key not in seen:  # the same job in two cities counts once
                    seen.add(key)
                    jobs.append({"employer": name, "title": title.strip(), "url": url, "role": role(title), "id": str(jid), "text": text})
        jobs.sort(key=lambda j: hashlib.sha1(j["id"].encode()).hexdigest())
        per, kept = Counter(), []
        for j in jobs:
            k = (j["employer"], j["role"])
            if per[k] < CAP:
                per[k] += 1
                kept.append(j)
        for j, t in zip(kept, ex.map(lambda j: strip(j["text"]()), kept)):
            j["text"] = t
    kept = [j for j in kept if len(j["text"]) > 400]
    out = {"date": dt.date.today().isoformat(), "cap": CAP, "boards": len(boards), "roles": {}, "skills": {}}
    for r, _ in ROLES:
        mine = [j for j in kept if j["role"] == r]
        out["roles"][r] = {"postings": len(mine), "employers": len({j["employer"] for j in mine}), "junior": sum(bool(re.search(JUNIOR, j["title"], re.I)) for j in mine)}
    for name, pat, caps in SKILLS:
        rx = re.compile(pat, 0 if caps else re.I)
        for j in kept:
            j.setdefault("skills", [])
            if rx.search(j["text"]):
                j["skills"].append(name)
        out["skills"][name] = {r: sum(name in j["skills"] for j in kept if j["role"] == r) for r, _ in ROLES}
    Path(__file__).with_name("skills.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps([{k: j[k] for k in ("employer", "title", "role", "url", "skills")} for j in kept], indent=1) + "\n")
    print({r: v for r, v in out["roles"].items()}, len({j["employer"] for j in kept}), "employers in all")
    for name, c in out["skills"].items():
        print(f"{name:45s}" + "".join(f"{100 * c[r] / max(out['roles'][r]['postings'], 1):5.0f}%" for r, _ in ROLES))


if __name__ == "__main__":
    main()
