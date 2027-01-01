#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# System device tree to BOOT.BIN and a disk image with AMD's EDF layers, no PetaLinux.
#   build_edf.sh <sdt folder> <work folder> <manifest tag>
# The tag must match the Vivado release that made the XSA. Needs repo, git and the Yocto packages.
set -euo pipefail
sdt=$(realpath "$1") work=$2 tag=$3 machine=rfsoc4x2-s3
mkdir -p "$work" && cd "$work"
top=$PWD

if [ ! -d .repo ]; then
  repo init -u https://github.com/Xilinx/yocto-manifests.git -b "refs/tags/$tag" -m default-edf.xml
fi
repo sync -j4

set +u                               # the Yocto set-up script reads unset variables
# shellcheck source=/dev/null
source edf-init-build-env            # leaves us in the build folder
set -u

layer=$top/sources/meta-$machine     # our machine lives in a layer of its own
if [ ! -d "$layer" ]; then
  bitbake-layers create-layer "$layer"
  bitbake-layers add-layer "$layer"
fi
gen-machine-conf parse-sdt --hw-description "$sdt" -c "$layer/conf" --machine-name "$machine"

MACHINE=$machine bitbake xilinx-bootbin                       # FSBL, PMU firmware, TF-A, U-Boot: boot.bin
MACHINE=amd-cortexa53-common bitbake edf-linux-disk-image     # kernel and root file system for any A53 RFSoC

wic=tmp/deploy/images/amd-cortexa53-common/edf-linux-disk-image-amd-cortexa53-common.rootfs.wic
[ -s "$wic" ] || xz -dk "$wic.xz"
# Older releases put wic on the PATH. From v26.11 it is a recipe that runs from its own sysroot.
if command -v wic >/dev/null; then
  run_wic() { wic "$@"; }
else
  bitbake wic-native -c addto_recipe_sysroot
  run_wic() { oe-run-native wic-native wic "$@"; }
fi
run_wic cp "tmp/deploy/images/$machine/boot.bin" "$wic:1"
run_wic ls "$wic:1"
echo "Write this to the card: $PWD/$wic"
