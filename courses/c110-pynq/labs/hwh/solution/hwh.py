# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Module 5 exercise, reference answer: read a .hwh file the way PYNQ does.

    python3 solution/hwh.py example.hwh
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
    blocks = modules(root)
    out = {}
    for r in find_ps(root).iter("MEMRANGE"):
        m = blocks[r.get("INSTANCE")]
        first, last = number(r.get("BASEVALUE")), number(r.get("HIGHVALUE"))
        out[path_of(m)] = {
            "type": m.get("VLNV"),
            "phys_addr": first,
            "addr_range": last - first + 1,
            "registers": registers(m),
        }
    return out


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
    blocks, source = modules(root), drivers_of_net(root)
    out = {}

    def follow(net, controller, index):
        if net not in source:
            return  # an input tied to nothing
        instance, port, _ = source[net]
        m = blocks[instance]
        if m.get("MODTYPE") != "xlconcat":
            out[f"{path_of(m)}/{port}"] = (controller, index)
            return
        inputs = [p for p in m.findall("PORTS/PORT") if p.get("NAME").startswith("In")]
        for p in sorted(inputs, key=lambda p: number(p.get("NAME")[2:])):
            follow(p.get("SIGNAME"), controller, index)
            index += width(p)

    for m in blocks.values():
        if m.get("MODTYPE") == "axi_intc":
            intr = next(p for p in m.findall("PORTS/PORT") if p.get("NAME") == "intr")
            follow(intr.get("SIGNAME"), path_of(m), 0)
    return out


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
