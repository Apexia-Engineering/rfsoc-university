# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 5 exercise: read a .hwh file the way PYNQ does.

    python3 starter/hwh.py example.hwh

Fill in ip_dict and interrupt_pins. The helpers are done. Use ElementTree's find, findall and iter;
every number in the file is a string.
"""
import sys
from xml.etree import ElementTree


def load(path):
    return ElementTree.parse(path).getroot()


def modules(root):
    """Every block in the design, by its INSTANCE name: the name the rest of the file uses."""
    return {m.get("INSTANCE"): m for m in root.iter("MODULE")}


def path_of(module):
    """The name PYNQ uses: the path in the block design without the leading slash."""
    return module.get("FULLNAME").lstrip("/")


def number(text):
    return int(text, 0)


def prop(element, name):
    """The VALUE of a <PROPERTY NAME="..."> child."""
    return next(p.get("VALUE") for p in element.findall("PROPERTY") if p.get("NAME") == name)


def find_ps(root):
    """The processing system: the block whose memory map says where everything is."""
    return next(m for m in root.iter("MODULE") if m.get("MODTYPE") == "zynq_ultra_ps_e")


def registers(module):
    """{'S2MM_DMASR': 0x34, ...} for a block whose packager described its registers, else {}."""
    return {r.get("NAME"): number(prop(r, "ADDRESS_OFFSET")) for r in module.iter("REGISTER")}


def ip_dict(root):
    """{'capture/axi_dma': {'type': ..., 'phys_addr': ..., 'addr_range': ..., 'registers': ...}}

    One entry for each <MEMRANGE> in the processing system's <MEMORYMAP>. INSTANCE names the block,
    BASEVALUE and HIGHVALUE are its first and last byte, and the block's own VLNV is its type.
    """
    raise NotImplementedError


def drivers_of_net(root):
    """{signal name: (INSTANCE, PORT, width)} for every output port in the design."""
    out = {}
    for name, m in modules(root).items():
        for p in m.findall("PORTS/PORT"):
            if p.get("DIR") == "O" and p.get("SIGNAME"):
                out[p.get("SIGNAME")] = (name, p.get("NAME"), width(p))
    return out


def width(port):
    return number(port.get("LEFT", "0")) - number(port.get("RIGHT", "0")) + 1


def interrupt_pins(root):
    """{'btns_gpio/ip2intc_irpt': ('axi_intc_0', 1), ...}: which controller input each pin drives.

    For every module of MODTYPE axi_intc, look at its `intr` port. Its SIGNAME is a net, and
    drivers_of_net says which output drives it.
    - If that output belongs to an xlconcat, its inputs In0, In1, ... fill the controller's inputs
      from 0 up, each as many as the input is wide. An input can be another xlconcat.
    - Otherwise it is the interrupt pin itself.
    """
    raise NotImplementedError


def main(path):
    root = load(path)
    info = root.find("SYSTEMINFO")
    print(f"{info.get('NAME')}: {info.get('DEVICE')}-{info.get('PACKAGE')}{info.get('SPEEDGRADE')}, {root.get('TIMESTAMP')}")
    for name, ip in sorted(ip_dict(root).items(), key=lambda kv: kv[1]["phys_addr"]):
        print(f"  0x{ip['phys_addr']:010X} {ip['addr_range'] // 1024:6d} KB  {name:28}{ip['type']}  {len(ip['registers'])} registers")
    for pin, (controller, index) in sorted(interrupt_pins(root).items(), key=lambda kv: kv[1]):
        print(f"  {controller}[{index}] <- {pin}")


if __name__ == "__main__":
    main(sys.argv[1])
