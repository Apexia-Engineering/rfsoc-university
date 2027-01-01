# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 QEMU lab (module 7). Linux host. No AMD tools, no board, no root.
#   sudo apt install qemu-system-arm device-tree-compiler
#   make fetch      download a kernel, a device tree and BusyBox (39 MB, checked by SHA-256)
#   make rootfs     pack rootfs/ and BusyBox into an initramfs
#   make run        boot with your uart-fix.dtsi; the log goes to build/boot.txt
#   make solution   boot with the finished fix
#   make noroot     boot with no root file system, to see the panic
#   make test       CI runs it: no downloads, no QEMU
#   make clean      keeps the downloads;  make distclean removes them too

PYTHON ?= python3
DTC    ?= dtc
FIX    ?= uart-fix.dtsi
LIMIT  ?= 600

.PHONY: fetch rootfs run solution noroot test clean distclean

fetch: downloads/linux

downloads/linux:
	bash fetch.sh

rootfs: build/initramfs.cpio.gz

build/initramfs.cpio.gz: rootfs/init mkinitramfs.py downloads/linux
	@mkdir -p build
	$(PYTHON) mkinitramfs.py --init rootfs/init --busybox downloads/busybox --out $@

build/board.dtb: $(FIX) downloads/linux FORCE
	@mkdir -p build
	$(DTC) -q -I dtb -O dts downloads/zynqmp-zcu102-rev1.0.dtb > build/board.dts
	cat $(FIX) >> build/board.dts
	$(DTC) -q -I dts -O dtb -o $@ build/board.dts

run: build/initramfs.cpio.gz build/board.dtb
	bash boot.sh build/board.dtb build/initramfs.cpio.gz $(LIMIT) | tee build/boot.txt

solution:
	$(MAKE) run FIX=solution/uart-fix.dtsi

noroot:
	$(MAKE) build/board.dtb FIX=solution/uart-fix.dtsi
	bash boot.sh build/board.dtb "" $(LIMIT) | tee build/noroot.txt

test:
	bash -n fetch.sh boot.sh
	$(PYTHON) -m pytest -q tests

FORCE:

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache

distclean: clean
	rm -rf downloads
