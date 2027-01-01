# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Build on the board, with the headers of its own kernel:   make && sudo insmod spectrum.ko
# Or from a PetaLinux or Yocto module recipe, which calls this file.
obj-m := spectrum.o
ccflags-y := -I$(src)/../../../../../capstone/sw
KDIR ?= /lib/modules/$(shell uname -r)/build

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
