Where these logs come from

good.txt, no-console.txt and no-root.txt were captured for this course on QEMU's xlnx-zcu102
machine, a software model of a Zynq UltraScale+ board, running Debian's arm64 kernel. QEMU loads
the kernel directly, so they start at the kernel: no FSBL, TF-A or U-Boot. Host messages from QEMU
itself were removed. Times are slow because the model ran on a busy two-core machine.
  good.txt         labs/qemu-zynqmp with the finished device tree fix
  no-console.txt   the same kernel and root file system without the fix
  no-root.txt      no initramfs, and root= names a card that is not there

no-pmufw.txt was captured on the same model from AMD's published ZCU102 TF-A and U-Boot
(github.com/Xilinx/soc-prebuilt-firmware). QEMU's model has no PMU, so no PMU firmware answers.

firmware-stages.txt is an excerpt, not our capture: the firmware lines of the ZCU102 boot log in
AMD's "PetaLinux to EDF Migration Guide", edf.docs.amd.com. Lines were left out to shorten it.
