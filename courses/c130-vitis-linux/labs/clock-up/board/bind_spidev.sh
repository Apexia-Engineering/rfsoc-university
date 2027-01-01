#!/bin/sh
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Give the clock chips to spidev, so that /dev/spidevB.0, .1 and .2 exist. As root, once after every start:
# Linux knows no driver for these chips, and what is written here is gone with the next boot.
#
#   bind_spidev.sh            the running system
#   bind_spidev.sh FOLDER     a made-up /sys, for the test
sys=${1:-/sys}
found=0
for dev in "$sys"/bus/spi/devices/*; do
    grep -q -e lmk04828 -e lmx2594 "$dev/of_node/compatible" 2>/dev/null || continue
    found=$((found + 1))
    [ -e "$dev/driver" ] && continue                # bound already
    echo spidev > "$dev/driver_override" && echo "${dev##*/}" > "$sys/bus/spi/drivers/spidev/bind" || exit 1
done
[ "$found" -eq 3 ] || { echo "found $found clock chips in the device tree, expected 3" >&2; exit 1; }
