#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Keep catalog.yaml, courses/ and the site in step.

    python tools/catalog.py check    validate catalog, versions, folders and lesson front matter
    python tools/catalog.py stubs    create index.md for any course that has no folder yet
    python tools/catalog.py export   write site/src/data/{catalog,versions}.json
    python tools/catalog.py all      stubs, export, check (what CI and `make catalog` run)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog.yaml"
VERSIONS = ROOT / "toolchains" / "versions.yaml"
COURSES = ROOT / "courses"
DATA = ROOT / "site" / "src" / "data"

STATUSES = {"planned", "drafting", "review", "published"}
HARDWARE = {"none", "rfsoc4x2", "zcu208-216", "rfsoc4x2-or-zcu216"}
REQUIRED = ("id", "code", "title", "group", "phase", "status", "hardware", "tools", "needs", "summary", "modules")
STATUS_LABEL = {"planned": "Planned", "drafting": "Being written", "review": "In review", "published": "Published"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
IGNORED_DIRS = {"_template"}

STUB = """---
title: "{code} · {title_q}"
sidebar_label: Overview
sidebar_position: 0
description: "{summary_q}"
---

{summary}

<CourseMeta id="{id}" />

## Planned modules

<ModuleList id="{id}" />

:::note[Status]
**{status_label}**, launching in Phase {phase}. Lessons appear here as they are written.
Want to help? See [CONTRIBUTING](https://github.com/Apexia-Engineering/rfsoc-university/blob/main/CONTRIBUTING.md).
:::
"""


def load(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def front_matter(md: Path) -> dict:
    text = md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    return yaml.safe_load(text[3:end]) or {}


def check(cat: dict, ver: dict) -> list[str]:
    errs: list[str] = []
    groups = {g["id"] for g in cat.get("groups", [])}
    tools = set((ver.get("tools") or {}).keys())
    texts = set((cat.get("texts") or {}).keys())
    courses = cat.get("courses", [])
    ids = [c.get("id") for c in courses]
    codes = [c.get("code") for c in courses]

    for dup in {i for i in ids if ids.count(i) > 1}:
        errs.append(f"duplicate course id: {dup}")
    for dup in {c for c in codes if codes.count(c) > 1}:
        errs.append(f"duplicate course code: {dup}")

    for c in courses:
        cid = c.get("id", "<missing id>")
        for key in REQUIRED:
            if key not in c:
                errs.append(f"{cid}: missing field '{key}'")
        if not ID_RE.match(str(cid)):
            errs.append(f"{cid}: id must be lowercase words joined by dashes")
        if c.get("group") not in groups:
            errs.append(f"{cid}: unknown group '{c.get('group')}'")
        if c.get("phase") not in (1, 2, 3, 4):
            errs.append(f"{cid}: phase must be 1 to 4")
        if c.get("status") not in STATUSES:
            errs.append(f"{cid}: status must be one of {sorted(STATUSES)}")
        if "board_optional" in c and not isinstance(c["board_optional"], bool):
            errs.append(f"{cid}: board_optional must be true or false")
        if c.get("hardware") not in HARDWARE:
            errs.append(f"{cid}: hardware must be one of {sorted(HARDWARE)}")
        for t in c.get("tools") or []:
            if t not in tools:
                errs.append(f"{cid}: tool '{t}' is not in toolchains/versions.yaml")
        for n in c.get("needs") or []:
            if n not in ids:
                errs.append(f"{cid}: needs unknown course '{n}'")
            if n == cid:
                errs.append(f"{cid}: needs itself")
        for t in c.get("texts") or []:
            if t not in texts:
                errs.append(f"{cid}: unknown text '{t}'")
        if not c.get("modules"):
            errs.append(f"{cid}: list at least one module")

    # requirements.txt pins agree with toolchains/versions.yaml
    req = ROOT / "requirements.txt"
    if req.exists():
        pins = dict(
            line.split("==", 1)
            for line in (l.split("#", 1)[0].strip() for l in req.read_text(encoding="utf-8").splitlines())
            if "==" in line
        )
        for name, ver_value in pins.items():
            entry = (ver.get("tools") or {}).get(name)
            if entry and str(entry.get("version")) != ver_value:
                errs.append(f"requirements.txt pins {name}=={ver_value}, versions.yaml says {entry.get('version')}")

    # prerequisites form no loop (the site's path finder relies on this)
    needs = {c["id"]: [n for n in c.get("needs") or [] if n in ids] for c in cat["courses"] if "id" in c}
    state: dict[str, int] = {}

    def walk(cid: str, trail: list[str]) -> None:
        if state.get(cid) == 2:
            return
        if state.get(cid) == 1:
            loop = trail[trail.index(cid):] + [cid]
            errs.append("prerequisite loop: " + " -> ".join(loop))
            return
        state[cid] = 1
        for n in needs.get(cid, []):
            walk(n, trail + [cid])
        state[cid] = 2

    for cid in needs:
        walk(cid, [])

    # folders on disk match the catalog exactly
    on_disk = {p.name for p in COURSES.iterdir() if p.is_dir() and p.name not in IGNORED_DIRS}
    for cid in sorted(set(ids) - on_disk):
        errs.append(f"{cid}: no folder courses/{cid}/ (run: python tools/catalog.py stubs)")
    for stray in sorted(on_disk - set(ids)):
        errs.append(f"courses/{stray}/ is not in catalog.yaml")
    for cid in sorted(set(ids) & on_disk):
        if not (COURSES / cid / "index.md").exists():
            errs.append(f"{cid}: courses/{cid}/index.md is missing")

    # lesson front matter names only pinned tools
    for md in COURSES.rglob("*.md"):
        rel = md.relative_to(ROOT)
        if any(part in IGNORED_DIRS for part in rel.parts) or "labs" in rel.parts:
            continue
        try:
            fm = front_matter(md)
        except yaml.YAMLError as e:
            errs.append(f"{rel}: bad front matter ({e})")
            continue
        for t in fm.get("tools") or []:
            if t not in tools:
                errs.append(f"{rel}: tool '{t}' is not in toolchains/versions.yaml")
    return errs


def stubs(cat: dict) -> int:
    made = 0
    for c in cat["courses"]:
        folder = COURSES / c["id"]
        index = folder / "index.md"
        if index.exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        index.write_text(
            STUB.format(
                id=c["id"],
                code=c["code"],
                title_q=c["title"].replace('"', '\\"'),
                summary=c["summary"],
                summary_q=c["summary"].replace('"', '\\"'),
                status_label=STATUS_LABEL[c["status"]],
                phase=c["phase"],
            ),
            encoding="utf-8",
        )
        made += 1
    return made


def export(cat: dict, ver: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "catalog.json").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (DATA / "versions.json").write_text(json.dumps(ver, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "all"
    cat, ver = load(CATALOG), load(VERSIONS)
    if cmd in ("stubs", "all"):
        n = stubs(cat)
        print(f"stubs: created {n} course folder(s)")
    if cmd in ("export", "all"):
        export(cat, ver)
        print(f"export: wrote {DATA.relative_to(ROOT)}/catalog.json and versions.json")
    if cmd in ("check", "all"):
        errs = check(cat, ver)
        for e in errs:
            print(f"error: {e}", file=sys.stderr)
        if errs:
            print(f"check: {len(errs)} problem(s)", file=sys.stderr)
            return 1
        print(f"check: {len(cat['courses'])} courses OK")
    if cmd not in ("stubs", "export", "check", "all"):
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
