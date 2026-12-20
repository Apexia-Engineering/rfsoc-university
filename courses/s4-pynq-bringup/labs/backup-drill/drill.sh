#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Backup drill for S4 module 7: back up, damage and restore a file that stands in for
# the board's SD card, with the same dd and gzip pipeline you use on the real card.
# Nothing here touches a disk: every command reads and writes files under build/.
#
#   ./drill.sh                    the full drill; ends with "drill PASS"
#   ./drill.sh --damaged-backup   the same, but the backup file gets cut short first;
#                                 the drill must refuse to restore it and exit 1
set -euo pipefail

work=build
card=$work/card.img
backup=$work/card-backup.img.gz
MiB=1048576

if command -v sha256sum >/dev/null; then
  sha() { sha256sum "$1" | cut -d' ' -f1; }          # Linux
else
  sha() { shasum -a 256 "$1" | cut -d' ' -f1; }      # macOS
fi

rm -rf "$work"
mkdir -p "$work"

# 1. A 64 MiB stand-in card: mostly empty space, 8 MiB of data, and one notebook.
dd if=/dev/zero of="$card" bs=$MiB count=64 2>/dev/null
head -c $((8 * MiB)) /dev/urandom > "$work/data.bin"
dd if="$work/data.bin" of="$card" bs=$MiB seek=4 conv=notrunc 2>/dev/null
printf 'spectrum notes, run 1\n' > "$work/notebook.txt"
dd if="$work/notebook.txt" of="$card" bs=$MiB seek=40 conv=notrunc 2>/dev/null
before=$(sha "$card")
echo "card     $(wc -c < "$card" | tr -d ' ') bytes  sha256 ${before:0:16}"

# 2. Back it up: read the whole card, compress on the way out, then test the archive.
dd if="$card" bs=$MiB 2>/dev/null | gzip -c > "$backup"
echo "backup   $(wc -c < "$backup" | tr -d ' ') bytes  (empty space compresses away)"

if [ "${1:-}" = "--damaged-backup" ]; then
  # A backup cut short: a full disk, a pulled USB stick, a copy that never finished.
  size=$(wc -c < "$backup" | tr -d ' ')
  head -c $((size / 2)) "$backup" > "$backup.part" && mv "$backup.part" "$backup"
  echo "backup   cut to $((size / 2)) bytes on purpose"
fi

if ! gzip -t "$backup" 2>/dev/null; then
  echo "drill FAIL: the backup is damaged (gzip -t failed). Do not restore it; make a new one." >&2
  exit 1
fi

# 3. Something goes wrong: the start of the card, where the boot partition lives, is overwritten.
dd if=/dev/urandom of="$card" bs=$MiB count=1 conv=notrunc 2>/dev/null
echo "damaged  sha256 $(sha "$card" | cut -c1-16)"

# 4. Restore and prove the card is bit-for-bit what it was.
gunzip -c "$backup" | dd of="$card" bs=$MiB conv=notrunc 2>/dev/null
after=$(sha "$card")
echo "restored sha256 ${after:0:16}"
if [ "$after" != "$before" ]; then
  echo "drill FAIL: the restored card does not match the original" >&2
  exit 1
fi
echo "drill PASS"
