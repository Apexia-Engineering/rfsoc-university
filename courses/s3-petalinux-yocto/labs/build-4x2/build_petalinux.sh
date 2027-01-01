#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# System device tree to SD card image with PetaLinux.   build_petalinux.sh <sdt folder> <work folder>
# Source PetaLinux's settings.sh first. Run as a normal user, on a local ext4 or xfs disk.
set -euo pipefail
sdt=$(realpath "$1") work=$2 name=rfsoc4x2-linux
: "${PETALINUX:?source the PetaLinux settings.sh first}"
mkdir -p "$work" && cd "$work"

[ -d "$name" ] || petalinux-create project --template zynqMP --name "$name"
cd "$name"
petalinux-config --get-hw-description "$sdt" --silentconfig
petalinux-build

# The bitstream that came with the hardware description, if there is one.
bit=$(find project-spec/hw-description images/linux -name '*.bit' 2>/dev/null | head -n1)
if [ -n "$bit" ]; then
  petalinux-package boot --u-boot --fpga "$bit" --force
else
  echo "No bitstream in the hardware description: BOOT.BIN will not program the PL"
  petalinux-package boot --u-boot --force
fi
petalinux-package wic
ls -l images/linux/BOOT.BIN images/linux/boot.scr images/linux/Image images/linux/petalinux-sdimage.wic*
