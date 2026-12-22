#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Render the social preview cards in card.html to PNG (1200 x 630).

    python3 site/social/render.py

Needs Playwright with Chromium (pip install playwright; playwright install chromium).
Writes site/static/img/social/<card>.png. Docusaurus uses default.png for every page
and the course cards on that course's pages (the `image` front matter).
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "static" / "img" / "social"
CARDS = ["default", "s1", "f2", "s4", "c101"]

OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    for card in CARDS:
        page.goto(f"{(HERE / 'card.html').as_uri()}?card={card}")
        page.wait_for_selector("body[data-ready='1']")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / f"{card}.png"))
        print("wrote", OUT / f"{card}.png")
    browser.close()
