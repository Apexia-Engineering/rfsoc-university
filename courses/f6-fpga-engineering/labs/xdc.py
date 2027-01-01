# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a constraints file (XDC) the way the F6 labs need it.

XDC is a small part of Tcl: one command per line, words split by spaces, [..]
for a nested command, {..} or ".." to group. This reader handles the commands
the labs use and stops with the line number on anything else, so a typo is
never skipped without a word. It is a teaching tool, not Vivado's parser.

    python xdc.py top.xdc        print every command as it was understood
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

# Commands the labs understand, with the options that take a value.
VALUE_OPTIONS = {
    "create_clock": {"-name", "-period", "-waveform"},
    "create_generated_clock": {"-name", "-source", "-divide_by", "-multiply_by", "-master_clock"},
    "set_input_delay": {"-clock"},
    "set_output_delay": {"-clock"},
    "set_clock_uncertainty": {"-from", "-to"},
    "set_input_jitter": set(),
    "set_clock_groups": {"-group", "-name"},
    "set_false_path": {"-from", "-to", "-through"},
    "set_max_delay": {"-from", "-to", "-through"},
    "set_min_delay": {"-from", "-to", "-through"},
    "set_multicycle_path": {"-from", "-to", "-through"},
    "set_property": {"-dict"},
    "set_units": {"-time"},
}
FLAG_OPTIONS = {
    "create_clock": {"-add"},
    "create_generated_clock": {"-add"},
    "set_input_delay": {"-max", "-min", "-add_delay", "-clock_fall"},
    "set_output_delay": {"-max", "-min", "-add_delay", "-clock_fall"},
    "set_clock_uncertainty": {"-setup", "-hold"},
    "set_clock_groups": {"-asynchronous", "-physically_exclusive", "-logically_exclusive"},
    "set_false_path": {"-setup", "-hold"},
    "set_max_delay": {"-datapath_only"},
    "set_min_delay": set(),
    "set_multicycle_path": {"-setup", "-hold", "-start", "-end"},
}
QUERIES = {"get_ports", "get_clocks", "get_cells", "get_pins", "get_nets", "all_inputs", "all_outputs"}


class XdcError(Exception):
    """A line the reader cannot understand."""


@dataclass
class Query:
    """An object query such as [get_ports {led[*]}]."""

    kind: str
    patterns: list[str]
    of: "Query | None" = None

    def match(self, name: str) -> bool:
        return any(name == p or fnmatchcase(name, p.replace("[", "[[]")) for p in self.patterns)

    def __str__(self) -> str:
        return f"[{self.kind} {' '.join(self.patterns)}]"


@dataclass
class Command:
    name: str
    line: int
    args: list = field(default_factory=list)      # positional words, in order
    opts: dict = field(default_factory=dict)      # -option: value, or True for a flag
    text: str = ""

    def targets(self) -> list[Query]:
        return [a for a in self.args if isinstance(a, Query)]


def _logical_lines(text: str):
    """Join lines that end in a backslash; drop comments and blank lines."""
    buf, start = "", 0
    for n, raw in enumerate(text.splitlines(), 1):
        if not buf:
            start = n
        line = raw.rstrip()
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        if buf.strip() and not buf.lstrip().startswith("#"):
            yield start, buf.strip()
        buf = ""
    if buf.strip():
        yield start, buf.strip()


def split_words(s: str, line: int) -> list[str]:
    """Split one command into Tcl words, keeping [..], {..} and ".." whole."""
    words, i = [], 0
    pairs = {"[": "]", "{": "}"}
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c == ";":                      # a trailing "; # comment"
            if s[i + 1:].strip().startswith("#") or not s[i + 1:].strip():
                break
            raise XdcError(f"line {line}: put one command on each line")
        if c == "#":
            raise XdcError(f"line {line}: a comment after a command needs ';' before the '#'")
        if c in pairs:
            close, depth, j = pairs[c], 0, i
            while j < len(s):
                depth += (s[j] == c) - (s[j] == close)
                if depth == 0:
                    break
                j += 1
            else:
                raise XdcError(f"line {line}: '{c}' is never closed")
            words.append(s[i:j + 1])
            i = j + 1
        elif c == '"':
            j = s.find('"', i + 1)
            if j < 0:
                raise XdcError(f"line {line}: quote is never closed")
            words.append(s[i:j + 1])
            i = j + 1
        else:
            j, depth = i, 0
            while j < len(s) and (depth or not (s[j].isspace() or s[j] == ";")):
                depth += (s[j] == "[") - (s[j] == "]")
                j += 1
            words.append(s[i:j])
            i = j
    return words


def _strip(w: str) -> str:
    return w[1:-1].strip() if len(w) > 1 and w[0] + w[-1] in ("{}", '""') else w


def _value(w: str, line: int, env: dict):
    """A word as an object query, a number or a string."""
    if w.startswith("$"):
        if w[1:] not in env:
            raise XdcError(f"line {line}: variable {w} is not set")
        return env[w[1:]]
    if w.startswith("[") and w.endswith("]"):
        inner = split_words(w[1:-1], line)
        if not inner:
            raise XdcError(f"line {line}: empty brackets")
        if inner[0] not in QUERIES:
            raise XdcError(f"line {line}: '{inner[0]}' is not an object query this reader knows")
        pats, of, k = [], None, 1
        while k < len(inner):
            if inner[k] == "-of_objects":
                of = _value(inner[k + 1], line, env)
                k += 2
                continue
            if inner[k] in ("-quiet", "-hierarchical", "-include_generated_clocks"):
                k += 1
                continue
            if inner[k].startswith("-"):
                raise XdcError(f"line {line}: option {inner[k]} is not handled")
            pats += _strip(inner[k]).split()
            k += 1
        return Query(inner[0], pats or ["*"], of)
    w = _strip(w)
    try:
        return float(w)
    except ValueError:
        return w


def parse(text: str) -> list[Command]:
    """Every command in the file, in order."""
    out, env = [], {}
    for line, s in _logical_lines(text):
        words = split_words(s, line)
        name = words[0]
        if name == "set" and len(words) == 3:
            env[words[1]] = _value(words[2], line, env)
            continue
        if name not in VALUE_OPTIONS:
            raise XdcError(f"line {line}: '{name}' is not a command this reader knows")
        cmd = Command(name, line, text=s)
        k = 1
        while k < len(words):
            w = words[k]
            if w.startswith("-") and not w[1:2].isdigit() and not w[1:2] == ".":
                if w in VALUE_OPTIONS[name]:
                    if k + 1 >= len(words):
                        raise XdcError(f"line {line}: {w} needs a value")
                    v = _value(words[k + 1], line, env)
                    if w == "-group":
                        cmd.opts.setdefault(w, []).append(v)
                    else:
                        cmd.opts[w] = v
                    k += 2
                    continue
                if w in FLAG_OPTIONS.get(name, set()):
                    cmd.opts[w] = True
                    k += 1
                    continue
                raise XdcError(f"line {line}: {name} has no option {w}")
            cmd.args.append(_value(w, line, env))
            k += 1
        out.append(cmd)
    return out


def read(path: str | Path) -> list[Command]:
    return parse(Path(path).read_text(encoding="utf-8"))


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        for c in read(sys.argv[1]):
            opts = " ".join(f"{k}={v}" for k, v in c.opts.items())
            print(f"line {c.line:3}: {c.name:24} {opts} {' '.join(str(a) for a in c.args)}")
    except XdcError as e:
        print(f"{sys.argv[1]}: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
