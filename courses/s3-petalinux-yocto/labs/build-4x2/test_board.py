# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Does board.dtsi, once compiled onto a tree, describe an RFSoC 4x2?   python3 test_board.py board.dtb

A device tree that compiles has been checked for spelling only. This checks the facts that
`make petalinux` and `make edf` rely on: 4 GB of memory, the PHY's address, and a 3.3 V card slot.
"""
import sys
from pathlib import Path

LABS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LABS), str(LABS / "device-tree")]
import dt_check  # noqa: E402
import fdt  # noqa: E402

root = fdt.parse(Path(sys.argv[1]).read_bytes())
gem = root.find("/axi/ethernet@ff0c0000")
phy = fdt.by_phandle(root, gem.cells("phy-handle")[0])
facts = {
    "4 GB of memory": dt_check.memory_bytes(root) == dt_check.DDR_BYTES,
    "the Ethernet PHY at address 15": phy is not None and phy.cells("reg") == [dt_check.PHY_ADDRESS],
    "a card slot that stays at 3.3 V": "no-1-8-v" in root.find("/axi/mmc@ff160000").props,
}
for fact, ok in facts.items():
    print(f"{'ok  ' if ok else 'BAD '} {fact}")
sys.exit(not all(facts.values()))
