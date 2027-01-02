#!/bin/busybox sh
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# /init of the experiments with the fake core.
bb=/bin/busybox
$bb mount -t proc proc /proc; $bb mount -t sysfs sys /sys; $bb mount -t devtmpfs dev /dev
$bb mkdir -p /b; $bb --install -s /b; export PATH=/b
/fakecore 0x30000000 & sleep 1
insmod /uio.ko; insmod /uio_pdrv_genirq.ko of_id=generic-uio; insmod /spectrum.ko
echo "@@ uio"; ls /dev/uio* /dev/spectrum 2>/dev/null
if [ -e /dev/uio0 ]; then
  echo '# specread -k 8 -n 4'; /specread -k 8 -n 4
  echo '# specread -k 0 -n 2'; /specread -k 0 -n 2
  echo '# grep -E "CPU|spectrum" /proc/interrupts'; grep -E "CPU|spectrum" /proc/interrupts
fi
if [ -e /dev/spectrum ]; then
  D=/sys/bus/platform/devices/30000000.spectrum
  echo "# cat avg_log2"; cat $D/avg_log2
  time cat /dev/spectrum > /tmp/a; ls -l /tmp/a; hexdump -s 7592 -n 16 -C /tmp/a
  echo 20 > $D/avg_log2; echo "exit $?"
  echo 12 > $D/avg_log2; time cat /dev/spectrum | wc -c
  grep -E "CPU|spectrum" /proc/interrupts
  rmmod spectrum; echo "rmmod $?"; ls /dev/spectrum
fi
dmesg | grep -i -E "spectrum|uio"
poweroff -f
