#!/bin/sh
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Is the Linux on this RFSoC healthy? Runs on the board, in any POSIX shell, as any user.
#   sh smoke.sh                or from your computer:  ssh user@board sh -s < smoke.sh
# Settings, for boards other than the RFSoC 4x2:
#   MEM_GB=4 CPUS=4 NET=eth0 sh smoke.sh
# R is a folder to read /proc and /sys from, for the tests.

R=${R:-}
MEM_GB=${MEM_GB:-4}
CPUS=${CPUS:-4}
NET=${NET:-}
bad=0

say() { printf '  %-5s %-10s %s\n' "$1" "$2" "$3"; }
ok() { say OK "$1" "$2"; }
no() { say BAD "$1" "$2"; bad=$((bad + 1)); }
note() { say NOTE "$1" "$2"; }

# Files under /proc/device-tree end in a zero byte.
model=
[ -r "$R/proc/device-tree/model" ] && model=$(tr -d '\000' < "$R/proc/device-tree/model")
echo "${model:-unknown board}, Linux $(cut -d' ' -f3 "$R/proc/version")"

n=$(grep -c '^processor' "$R/proc/cpuinfo")
if [ "$n" -eq "$CPUS" ]; then ok cpus "$n"; else no cpus "$n, expected $CPUS: a core did not start"; fi

kb=$(awk '/^MemTotal/ {print $2}' "$R/proc/meminfo")
mb=$((kb / 1024))
if [ "$mb" -gt $((MEM_GB * 1024)) ]; then
  no memory "$mb MB, more than the board has: wrong memory node in the device tree"
elif [ "$mb" -lt $((MEM_GB * 1024 * 85 / 100)) ]; then
  no memory "$mb MB of $((MEM_GB * 1024)): a bank is missing from the device tree"
else
  ok memory "$mb MB of $((MEM_GB * 1024)), the rest is the kernel's"
fi

root=$(awk '$2 == "/" {r = $1 " " $3} END {print r}' "$R/proc/mounts")
case $root in
  *mmcblk*|*nvme*|*sd[a-z]*) ok root "$root" ;;
  *:/*) ok root "$root (over the network)" ;;
  rootfs*|*tmpfs*|*ramfs*|*ram0*) note root "$root: in memory, so changes vanish at power-off" ;;
  *) note root "$root" ;;
esac

state=$(cat "$R/sys/class/fpga_manager/fpga0/state" 2>/dev/null)
if [ "$state" = operating ]; then ok pl "programmed"; else note pl "${state:-no FPGA manager}: no bitstream loaded yet"; fi

for port in "$R"/sys/class/net/eth* "$R"/sys/class/net/en*; do
  [ -n "$NET" ] || [ ! -e "$port" ] || NET=${port##*/}
done
if [ -z "$NET" ]; then
  no network "no Ethernet port: the driver or the device tree node is missing"
elif [ "$(cat "$R/sys/class/net/$NET/carrier" 2>/dev/null)" = 1 ]; then
  ok network "$NET up at $(cat "$R/sys/class/net/$NET/speed") Mb/s"
else
  note network "$NET has no link: check the cable, then the PHY address"
fi

up=$(cut -d. -f1 "$R/proc/uptime")
ok uptime "$up s"

if [ "$bad" -eq 0 ]; then echo "PASS"; else echo "FAIL: $bad"; exit 1; fi
