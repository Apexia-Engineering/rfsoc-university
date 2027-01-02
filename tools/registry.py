#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Collect the limits, glossary and interview registries, and check them.

    python tools/registry.py check     validate every entry
    python tools/registry.py export    write site/src/data/{limits,glossary,questions,lessons}.json
    python tools/registry.py terms     list every glossary term already defined
    python tools/registry.py dump [course]   print the registries as JSON, with that course's errors

Sources: courses/<course>/limits.yaml, courses/<course>/questions.yaml,
glossary/*.yaml (shared terms) and courses/<course>/glossary.yaml (terms only that course needs).
Each file is a list of entries. A large course may split one into limits-a.yaml, limits-b.yaml and so on. STYLE.md, "Judging results", says how to write them.
lessons.json holds each lesson's title and front matter for the reference pages.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
COURSES = ROOT / "courses"
DATA = ROOT / "site" / "src" / "data"
VERDICTS = {"normal", "check", "wrong"}
BASES = {"physics", "arithmetic", "datasheet", "rule-of-thumb", "simulated"}
LEVELS = {"new-grad", "engineer", "senior"}
WEIGHTS = {"core", "useful", "reference"}
LIMIT_KEYS = {"id", "quantity", "context", "unit", "zones", "basis", "why", "source", "lesson"}
QUESTION_KEYS = {"id", "level", "question", "answer", "weak", "follow", "lesson"}
TERM_KEYS = {"id", "term", "short", "aliases", "more", "lesson"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def catalog() -> dict:
    return yaml.safe_load((ROOT / "catalog.yaml").read_text(encoding="utf-8"))


def prefix(course: str) -> str:
    return course.split("-")[0]


def lesson_files(course: Path) -> list[Path]:
    return sorted(p for p in course.glob("*.md*") if p.suffix in (".md", ".mdx") and p.stem != "index")


def front_matter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise SystemExit(f"{path.relative_to(ROOT)}: the front matter is not valid YAML\n{e}") from None


def slug(path: Path) -> str:
    """Docusaurus drops the NN- number prefix from the URL."""
    return re.sub(r"^\d+-", "", path.stem)


def collect() -> tuple[dict, list[str]]:
    errs: list[str] = []
    order = [c["id"] for c in catalog()["courses"]]
    out: dict = {"limits": {}, "questions": {}, "glossary": {}, "lessons": []}
    seen_term: dict[str, str] = {}

    def read(path: Path) -> list[dict]:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        except yaml.YAMLError as e:
            errs.append(f"{path.relative_to(ROOT)}: {e}")
            return []
        if not isinstance(data, list):
            errs.append(f"{path.relative_to(ROOT)}: must be a list of entries")
            return []
        return data

    def clean(where: str, e: dict, keys: set[str], need: tuple[str, ...]) -> bool:
        bad = set(e) - keys
        if bad:
            errs.append(f"{where}: unknown field(s) {sorted(bad)}")
        miss = [k for k in need if not e.get(k)]
        if miss:
            errs.append(f"{where}: missing {miss}")
        for k, v in e.items():
            if isinstance(v, str) and ("\u2014" in v or "\u2013" in v):
                errs.append(f"{where}: {k} uses a dash character; write 'to' or a comma")
        return not miss

    def lesson_ok(where: str, e: dict, course: str | None) -> None:
        ref = e.get("lesson")
        if not ref:
            return
        cid, _, name = str(ref).partition("/")
        folder = COURSES / cid
        if not folder.is_dir() or (name and name not in {slug(p) for p in lesson_files(folder)}):
            errs.append(f"{where}: lesson '{ref}' does not exist (use <course-id>/<page-slug> without the number)")

    def add_term(where: str, e: dict) -> None:
        if not clean(where, e, TERM_KEYS, ("id", "term", "short")):
            return
        if not ID_RE.match(e["id"]):
            errs.append(f"{where}: bad id")
        if len(e["short"]) > 330:
            errs.append(f"{where}: short is {len(e['short'])} characters; keep it under 330 and put the rest in more")
        lesson_ok(where, e, None)
        for k in {e["id"], e["term"].lower(), *(a.lower() for a in e.get("aliases") or [])}:
            if k in seen_term:
                errs.append(f"{where}: '{k}' is already defined in {seen_term[k]}")
            seen_term[k] = where
        out["glossary"][e["id"]] = e

    for path in sorted((ROOT / "glossary").glob("*.yaml")):
        for e in read(path):
            add_term(f"{path.relative_to(ROOT)}:{e.get('id')}", e)

    for cid in order:
        folder = COURSES / cid
        if not folder.is_dir():
            continue
        pre = prefix(cid)
        for e in (e for f in sorted(folder.glob("glossary*.yaml")) for e in read(f)):
            add_term(f"{cid}/glossary.yaml:{e.get('id')}", e)
        for e in (e for f in sorted(folder.glob("limits*.yaml")) for e in read(f)):
            where = f"{cid}/limits.yaml:{e.get('id')}"
            if not clean(where, e, LIMIT_KEYS, ("id", "quantity", "zones", "basis", "why", "lesson")):
                continue
            if e["id"] in out["limits"]:
                errs.append(f"{where}: duplicate id")
            if not ID_RE.match(e["id"]) or not e["id"].startswith(pre + "-"):
                errs.append(f"{where}: id must look like {pre}-short-name")
            if e["basis"] not in BASES:
                errs.append(f"{where}: basis must be one of {sorted(BASES)}")
            zones = e["zones"]
            if len(zones) < 2 or len(zones) > 6:
                errs.append(f"{where}: use 2 to 6 zones")
            last = None
            for i, z in enumerate(zones):
                if set(z) - {"upto", "verdict", "says"} or z.get("verdict") not in VERDICTS or not z.get("says"):
                    errs.append(f"{where}: zone {i + 1} needs verdict (normal, check, wrong) and says")
                if i < len(zones) - 1:
                    if not isinstance(z.get("upto"), (int, float)):
                        errs.append(f"{where}: zone {i + 1} needs a numeric upto")
                    elif last is not None and z["upto"] <= last:
                        errs.append(f"{where}: zones must rise")
                    last = z.get("upto")
                elif "upto" in z:
                    errs.append(f"{where}: the last zone has no upto")
            if not any(z.get("verdict") == "normal" for z in zones):
                errs.append(f"{where}: no normal zone")
            if e["basis"] == "datasheet" and not e.get("source"):
                errs.append(f"{where}: a datasheet limit needs a source")
            lesson_ok(where, e, cid)
            out["limits"][e["id"]] = {**e, "course": cid}
        for e in (e for f in sorted(folder.glob("questions*.yaml")) for e in read(f)):
            where = f"{cid}/questions.yaml:{e.get('id')}"
            if not clean(where, e, QUESTION_KEYS, ("id", "level", "question", "answer", "weak", "lesson")):
                continue
            if e["id"] in out["questions"]:
                errs.append(f"{where}: duplicate id")
            if not e["id"].startswith(pre + "-ask-"):
                errs.append(f"{where}: id must look like {pre}-ask-short-name")
            if e["level"] not in LEVELS:
                errs.append(f"{where}: level must be one of {sorted(LEVELS)}")
            lesson_ok(where, e, cid)
            out["questions"][e["id"]] = {**e, "course": cid}
        for p in lesson_files(folder):
            fm = front_matter(p)
            if fm.get("weight") and fm["weight"] not in WEIGHTS:
                errs.append(f"{p.relative_to(ROOT)}: weight must be one of {sorted(WEIGHTS)}")
            out["lessons"].append(
                {
                    "id": f"{cid}/{slug(p)}",
                    "course": cid,
                    "title": fm.get("title", p.stem),
                    "label": fm.get("sidebar_label", ""),
                    **{k: fm[k] for k in ("weight", "matters", "rfsoc_book") if fm.get(k)},
                }
            )
    return out, errs


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    if cmd not in ("check", "export", "terms", "dump"):
        print(__doc__)
        return 2
    out, errs = collect()
    if cmd == "dump":
        only = argv[2] if len(argv) > 2 else ""
        out["errors"] = [e for e in errs if only in e or e.startswith("glossary/")]
        print(json.dumps(out, ensure_ascii=False))
        return 0
    if cmd == "terms":
        for t in sorted(out["glossary"].values(), key=lambda t: t["term"].lower()):
            print(f"{t['id']}: {t['term']}" + (f" ({', '.join(t['aliases'])})" if t.get("aliases") else ""))
        return 0
    for e in errs:
        print(f"error: {e}", file=sys.stderr)
    if cmd == "export":
        DATA.mkdir(parents=True, exist_ok=True)
        for name in ("limits", "glossary", "questions", "lessons"):
            (DATA / f"{name}.json").write_text(json.dumps(out[name], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"registry: {len(out['limits'])} limits, {len(out['glossary'])} terms, {len(out['questions'])} questions, "
        f"{len(out['lessons'])} lessons" + (f", {len(errs)} problem(s)" if errs else " OK")
    )
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
