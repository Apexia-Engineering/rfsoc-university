# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build a bare-metal program of 130 modules 2 to 6 with Vitis, from nothing.

    vitis -s build.py hello --xsa ../../../c120-vivado-rtl/labs/gpio-blinky-vivado/build/gpio_blinky_top.xsa
    vitis -s build.py dma   --xsa ../dma-loop-vivado/build/dma_loop_wrapper.xsa
    vitis -s build.py dma   --xsa ... --src app      your version instead of the reference answer

It makes a workspace in build/<program>: a platform from the XSA, a standalone domain for the processor,
and the application. The calls are the ones AMD documents for the Python API in UG1400. Run it from a
shell in which the Vitis settings are loaded (S2).
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CPUS = {"a53": "psu_cortexa53_0", "r5": "psu_cortexr5_0"}
CONSOLE = "psu_uart_1"   # the RFSoC 4x2 has its serial port on UART1, not on UART0

# program: (lab, the file you write, the rest, libraries beyond the usual ones)
PROGRAMS = {
    "hello": ("hello", "fixed.c", ["fixed.h", "hello.c"], []),
    "blink": ("gpio-driver", "leds.c", ["leds.h", "main.c"], []),
    "dma": ("dma-coherency", "stream_dma.c", ["stream_dma.h", "main.c"], []),
    "ticker": ("irq-ticker", "ticker.c", ["ticker.h", "main.c"], []),
    "rf": ("rfdc-host", "rf.c", ["rf.h", "main.c"], ["rfdc", "metal"]),
}


def arguments(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", choices=sorted(PROGRAMS))
    ap.add_argument("--xsa", type=Path, required=True)
    ap.add_argument("--core", choices=sorted(CPUS), default="a53")
    ap.add_argument("--src", choices=["solution", "app"], default="solution")
    return ap.parse_args(argv)


def build(program: str, xsa: Path, core: str = "a53", src: str = "solution") -> Path:
    import vitis

    if not xsa.is_file():
        sys.exit(f"no such file: {xsa}. Export it from Vivado first (course 120, module 14)")
    lab, yours, rest, libraries = PROGRAMS[program]
    cpu, domain_name = CPUS[core], f"standalone_{CPUS[core]}"
    work = HERE / "build" / program
    shutil.rmtree(work, ignore_errors=True)   # a workspace is a result. What you wrote lives in the lab
    work.mkdir(parents=True)

    client = vitis.create_client()
    client.set_workspace(path=str(work))
    platform = client.create_platform_component(name="platform", hw_design=str(xsa.resolve()), os="standalone",
                                                cpu=cpu, domain_name=domain_name)
    domain = platform.get_domain(name=domain_name)
    console = domain.get_config(option="os", param="standalone_stdout")["value"]
    print(f"console: {console}")
    if console != CONSOLE:
        domain.set_config(option="os", param="standalone_stdout", value=CONSOLE)
        domain.set_config(option="os", param="standalone_stdin", value=CONSOLE)
    platform = client.get_component(name="platform")
    platform.build()

    xpfm = work / "platform" / "export" / "platform" / "platform.xpfm"
    app = client.create_app_component(name=program, platform=str(xpfm), domain=domain_name, template="empty_application")
    app = client.get_component(name=program)
    app.import_files(from_loc=str(HERE.parent / lab / src), files=[yours], dest_dir_in_cmp="src")
    app.import_files(from_loc=str(HERE.parent / lab / "app"), files=rest, dest_dir_in_cmp="src")
    if libraries:
        app.set_app_config(key="USER_LINK_LIBRARIES", values=libraries)
    app.build()

    elf = work / program / "build" / f"{program}.elf"
    if not elf.is_file():
        sys.exit(f"the build left no {elf.name}. Read the messages above from the first error down")
    print(f"built {elf.relative_to(HERE)}")
    return elf


if __name__ == "__main__":
    a = arguments(sys.argv[1:])
    build(a.program, a.xsa, a.core, a.src)
