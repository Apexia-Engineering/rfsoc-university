# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a flattened device tree (.dtb) with nothing but Python.

The same format holds two things you meet in this course: the device tree the kernel boots with,
and a FIT image such as PetaLinux's image.ub, which is a device tree whose properties hold the
kernel. Format: the Devicetree Specification, chapter 5.
"""
from __future__ import annotations

import struct

MAGIC = 0xD00DFEED
BEGIN_NODE, END_NODE, PROP, NOP, END = 1, 2, 3, 4, 9


class Node:
    def __init__(self, name: str, path: str):
        self.name, self.path = name, path
        self.props: dict[str, bytes] = {}
        self.children: dict[str, "Node"] = {}

    def walk(self):
        yield self
        for c in self.children.values():
            yield from c.walk()

    def find(self, path: str) -> "Node | None":
        node = self
        for part in [p for p in path.split("/") if p]:
            node = node.children.get(part)
            if node is None:
                return None
        return node

    def cells(self, prop: str) -> list[int]:
        raw = self.props.get(prop, b"")
        return list(struct.unpack(f">{len(raw) // 4}I", raw[: len(raw) // 4 * 4]))

    def strings(self, prop: str) -> list[str]:
        raw = self.props.get(prop, b"")
        return [s.decode("ascii", "replace") for s in raw.split(b"\0") if s]

    def text(self, prop: str) -> str:
        return (self.strings(prop) or [""])[0]


def parse(blob: bytes) -> Node:
    if len(blob) < 40:
        raise ValueError("too short to be a device tree")
    magic, total, off_struct, off_strings = struct.unpack(">4I", blob[:16])
    if magic != MAGIC:
        raise ValueError(f"not a device tree: starts 0x{magic:08x}, expected 0x{MAGIC:08x}")
    if total > len(blob):
        raise ValueError(f"cut short: the header says {total} bytes, the file has {len(blob)}")
    at, root, stack = off_struct, None, []
    while True:
        (token,) = struct.unpack(">I", blob[at:at + 4])
        at += 4
        if token == BEGIN_NODE:
            end = blob.index(b"\0", at)
            name = blob[at:end].decode("ascii")
            at = (end + 4) & ~3
            path = (stack[-1].path.rstrip("/") + "/" + name) if stack else "/"
            node = Node(name, path)
            if stack:
                stack[-1].children[name] = node
            else:
                root = node
            stack.append(node)
        elif token == END_NODE:
            stack.pop()
        elif token == PROP:
            length, nameoff = struct.unpack(">2I", blob[at:at + 8])
            at += 8
            s = off_strings + nameoff
            stack[-1].props[blob[s:blob.index(b"\0", s)].decode("ascii")] = blob[at:at + length]
            at = (at + length + 3) & ~3
        elif token == END:
            return root
        elif token != NOP:
            raise ValueError(f"bad token {token} at byte {at - 4}")


def by_phandle(root: Node, handle: int) -> Node | None:
    return next((n for n in root.walk() if n.cells("phandle") == [handle]), None)
