#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Render the social preview cards in card.html to PNG (1200 x 630).

    python3 site/social/render.py

Needs Playwright with Chromium (pip install playwright; playwright install chromium).
Writes site/static/img/social/<card>.png. Docusaurus uses default.png for every page
and the course cards on that course's pages (the `image` front matter).
"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "static" / "img" / "social"
CARDS = ["default", "s1", "f2", "s4", "c101"]

# The other courses share one layout: the title, the catalog's summary, and one of the
# course's own limits. course id: (file name, headline lines, limit id)
COURSES = {
    "s2-vivado-vitis": ("s2", ["Vivado and", "Vitis, set", "up right"], "s2-build-ram"),
    "s3-petalinux-yocto": ("s3", ["Your own", "Linux for", "the board"], "s3-boot-bin-size"),
    "s5-casper-setup": ("s5", ["CASPER,", "installed", "and proven"], "s5-clock-error"),
    "s6-matlab-setup": ("s6", ["MATLAB", "to HDL,", "set up"], "s6-mean-error"),
    "s7-zcu208-216-bringup": ("s7", ["First power", "on a ZCU208", "or ZCU216"], "s7-die-temp"),
    "f1-verilog": ("f1", ["Verilog,", "from wires", "to a UART"], "f1-lut-per-bit"),
    "f3-verification": ("f3", ["Tests that", "catch", "real bugs"], "f3-expected-hits"),
    "f4-dsp-for-fpgas": ("f4", ["DSP that", "fits the", "fabric"], "f4-fft-floor-4096"),
    "f5-rf-sampling": ("f5", ["RF sampling", "for the", "RFSoC"], "f5-adc-snr"),
    "f6-fpga-engineering": ("f6", ["Clocks,", "timing", "and CDC"], "f6-wns"),
    "f7-building-blocks": ("f7", ["What the", "chip is", "made of"], "f7-fabric-fmax"),
    "f8-numpy-to-fpga": ("f8", ["From", "NumPy", "to FPGA"], "f8-db-per-bit"),
    "c110-pynq": ("c110", ["Overlays,", "DMA and", "dashboards"], "c110-dma-rate"),
    "c120-vivado-rtl": ("c120", ["A blank", "project to", "an RF path"], "c120-hp-throughput"),
    "c130-vitis-linux": ("c130", ["Bare metal", "and Linux", "on RFSoC"], "c130-tile-state"),
    "c140-hls": ("c140", ["DSP kernels", "in C++", "with HLS"], "c140-estimated-period"),
    "c150-casper": ("c150", ["A CASPER", "instrument", "on the 4x2"], "c150-rfdc-state"),
    "c160-model-based": ("c160", ["From a", "model to", "hardware"], "c160-worst-case-gain"),
    "c201-multi-tile-sync": ("c201", ["Every tile", "on the same", "sample"], "c201-sysref-frequency"),
    "c210-coherence": ("c210", ["Channels", "that add", "up"], "c210-combine-snr"),
    "c220-multi-board-sync": ("c220", ["Two boards,", "one sense", "of time"], "c220-gpsdo-pps"),
    "c230-wideband-datapaths": ("c230", ["Gigahertz", "of band,", "no gaps"], "c230-ddr-write"),
    "c250-rf-hardware": ("c250", ["The parts", "around", "the chip"], "c250-return-loss"),
    "e1-quantum-qick": ("e1", ["Qubit", "control", "with QICK"], "e1-readout-fidelity"),
    "e2-radio-astronomy": ("e2", ["Radio", "telescopes", "on RFSoC"], "e2-scatter-ratio"),
}
BOARDS = {"none": "None needed", "rfsoc4x2": "RFSoC 4x2", "zcu208-216": "ZCU208 · ZCU216", "rfsoc4x2-or-zcu216": "4x2 · ZCU216"}


def extra_cards() -> dict:
    data = HERE.parent / "src" / "data"
    catalog = {c["id"]: c for c in json.loads((data / "catalog.json").read_text())["courses"]}
    limits = json.loads((data / "limits.json").read_text())
    cards = {}
    for cid, (name, title, limit_id) in COURSES.items():
        c, limit = catalog[cid], limits[limit_id]
        labs = len(list((HERE.parent.parent / "courses" / cid / "labs").glob("*/lab.yaml")))
        zones = [{"verdict": z["verdict"], "edge": f"{z['upto']:,}".replace("-", "−") if z.get("upto") is not None else ""} for z in limit["zones"]]
        # two neighbours with the same verdict read as one on a small picture
        zones = [z for i, z in enumerate(zones) if i == len(zones) - 1 or zones[i + 1]["verdict"] != z["verdict"]]
        cards[name] = {
            "eyebrow": f"RFSoC University · {c['code']}",
            "title": title,
            "sub": c["summary"],
            "settings": [["Left and right limits", ""], ["Free and open", "hot"]],
            "view": "limits",
            "limit": {"quantity": limit["quantity"].replace("`", ""), "unit": limit.get("unit") or "", "zones": zones},
            "readout": [["Modules", str(len(c["modules"]))], ["Labs", str(labs)], ["Board", BOARDS.get(c["hardware"], c["hardware"]), "hot"]],
        }
    return cards

OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    extra = extra_cards()
    page.add_init_script(f"window.EXTRA_CARDS = {json.dumps(extra)};")
    for card in [*CARDS, *extra]:
        page.goto(f"{(HERE / 'card.html').as_uri()}?card={card}")
        page.wait_for_selector("body[data-ready='1']")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / f"{card}.png"))
        print("wrote", OUT / f"{card}.png")
    browser.close()
