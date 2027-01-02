#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Boot the kernel on QEMU's model of a ZCU102.   boot.sh <dtb> <initramfs or ""> <seconds>
# -m 2G: this model puts memory above 2 GB at the wrong address when it loads the kernel itself.
set -euo pipefail
dtb=$1 initrd=$2 limit=$3
args="earlycon console=ttyPS0,115200 panic=-1"
if [ -n "$initrd" ]; then
  args="$args rdinit=/init"
  set -- -initrd "$initrd"
else
  args="$args root=/dev/mmcblk0p2 rw"
  set --
fi
command -v qemu-system-aarch64 >/dev/null || { echo "sudo apt install qemu-system-arm"; exit 1; }
timeout "$limit" qemu-system-aarch64 -M xlnx-zcu102 -m 2G -smp 4 \
  -display none -audio none -serial stdio -monitor none -no-reboot \
  -kernel downloads/linux -dtb "$dtb" "$@" -append "$args" < /dev/null 2> build/qemu-messages.txt
