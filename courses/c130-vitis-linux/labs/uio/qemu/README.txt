How the logs in this folder were made
=====================================

They are captures, not examples. A real Linux kernel (Debian 6.12 for arm64) ran on QEMU's model of a
ZCU102, which has the processors, the interrupt controller and the timers of a Zynq UltraScale+ chip.
It has no PL. So fakecore.c plays the spectrum core: its registers are 64 KB of DDR that the device tree
keeps away from the kernel, and its interrupt is that of timer TTC0, shared interrupt 36.

QEMU ran on a busy two-core computer. Every time in these logs is the emulator's. None of them says
anything about a board. The lines about PCIe and the inter-processor interrupts are cut out.

  five-nodes.txt        one good device tree node and four broken ones (five-nodes.dtsi)
  storm.txt             timer.c with and without clearing the cause of the interrupt
  uio-good.txt          labs/uio/app/specread.c with solution/spec_uio.c (fake-core.dtsi)
  uio-off-by-32.txt     the same with the GIC's own number in the device tree
  uio-small-window.txt  the same with reg covering 4 KB
  uio-stale.txt         the same as uio-good, with a fake core that notices a start 0.1 ms late
  kernel-driver.txt     labs/uio/kernel/spectrum.c in place of UIO

To repeat it you need the kernel, the device tree and BusyBox of S3's labs/qemu-zynqmp (make fetch),
the same UART fix, an aarch64 cross compiler, and from Debian's archive the matching linux-headers and
linux-image packages: uio.ko comes from the second, and uio_pdrv_genirq.ko is built from the kernel's
own drivers/uio/uio_pdrv_genirq.c, because Debian leaves it out. Programs are linked statically. The
kernel command line needs iomem=relaxed, or Linux does not let fakecore share the memory of a driver.
