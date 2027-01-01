# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Driver binding by the rules of pynq.overlay, and an overlay built from a description.

PYNQ builds the description from the .hwh file. Here you write it, or parse it in module 5's lab.
"""
from __future__ import annotations

import warnings

from .bus import MMIO, Bus
from .intc import Interrupt

_ip_drivers: dict[str, type] = {}
_hierarchy_drivers: list[type] = []


class UnsupportedConfiguration(Exception):
    """Raise this in a driver's __init__ to fall back to DefaultIP with a warning."""


class DefaultIP:
    """mmio, read() and write(), plus one Interrupt attribute for each connected interrupt pin."""

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        for vlnv in cls.__dict__.get("bindto", ()):
            _ip_drivers[vlnv] = cls
            _ip_drivers[vlnv.rpartition(":")[0]] = cls

    def __init__(self, description: dict):
        self.device = description["device"]
        self.mmio = MMIO(description["phys_addr"], description["addr_range"], self.device)
        self._interrupts = description.get("interrupts", {})
        for pin, details in self._interrupts.items():
            setattr(self, pin, Interrupt(details["intc"], details["intc_base"], details["index"]))

    def read(self, offset: int = 0) -> int:
        return self.mmio.read(offset)

    def write(self, offset: int, value: int | bytes) -> None:
        self.mmio.write(offset, value)


class _Node:
    """Makes each driver on first use, as PYNQ does."""

    def __init__(self, description: dict):
        self.description = description

    def __getattr__(self, key: str):
        if key.startswith("__") or "description" not in self.__dict__:
            raise AttributeError(key)
        d = self.description
        if key in d["hierarchies"]:
            made = d["hierarchies"][key]["driver"](d["hierarchies"][key])
        elif key in d["ip"]:
            try:
                made = d["ip"][key]["driver"](d["ip"][key])
            except UnsupportedConfiguration as e:
                warnings.warn(f"Configuration if IP {key} not supported: {e.args}", UserWarning, stacklevel=2)
                made = DefaultIP(d["ip"][key])
        else:
            raise AttributeError(f"Could not find IP or hierarchy {key} in overlay")
        setattr(self, key, made)
        return made


class DefaultHierarchy(_Node):
    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        if "checkhierarchy" in cls.__dict__:
            _hierarchy_drivers.insert(0, cls)  # the newest class is asked first

    @staticmethod
    def checkhierarchy(description: dict) -> bool:
        return False


class FakeOverlay(_Node):
    """An overlay from a flat ip_dict: {'capture/axi_dma': {'type', 'phys_addr', 'addr_range', ...}}."""

    def __init__(self, ip_dict: dict[str, dict], device: Bus, ignore_version: bool = False):
        self.ip_dict = ip_dict
        root = {"ip": {}, "hierarchies": {}, "fullpath": ""}
        for path, details in ip_dict.items():
            node = root
            *parents, name = path.split("/")
            for p in parents:
                full = f"{node['fullpath']}/{p}".lstrip("/")
                node = node["hierarchies"].setdefault(p, {"ip": {}, "hierarchies": {}, "fullpath": full})
            node["ip"][name] = {**details, "fullpath": path, "device": device}
        self._assign(root, ignore_version)
        super().__init__(root)

    def _assign(self, node: dict, ignore_version: bool) -> None:
        for sub in node["hierarchies"].values():
            self._assign(sub, ignore_version)
            sub["driver"] = next((h for h in _hierarchy_drivers if h.checkhierarchy(sub)), DefaultHierarchy)
        for ip in node["ip"].values():
            vlnv, vln = ip["type"], ip["type"].rpartition(":")[0]
            ip["driver"] = _ip_drivers.get(vlnv, DefaultIP)
            if ip["driver"] is DefaultIP and vln in _ip_drivers:
                if ignore_version:
                    ip["driver"] = _ip_drivers[vln]
                else:
                    others = ", ".join(v for v in _ip_drivers if v.startswith(vln + ":"))
                    warnings.warn(
                        f"IP {ip['fullpath']} is of type {vlnv} and driver found for [{others}]. "
                        "Use ignore_version=True to use this driver.",
                        UserWarning,
                        stacklevel=3,
                    )
