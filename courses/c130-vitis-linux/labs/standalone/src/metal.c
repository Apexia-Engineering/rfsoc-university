// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include <metal/device.h>

enum metal_log_level metal_level = METAL_LOG_WARNING;   // libmetal's own default
static struct metal_device *known;

int metal_init(const struct metal_init_params *params) { metal_level = params->log_level; return 0; }
void *metal_allocate_memory(unsigned int size) { return calloc(1, size); }

void metal_io_init(struct metal_io_region *io, void *virt, const metal_phys_addr_t *physmap, size_t size,
                   unsigned page_shift, unsigned int mem_flags, const void *ops) {
    (void)physmap; (void)size; (void)page_shift; (void)mem_flags; (void)ops;
    io->base = (uintptr_t)virt;   // bare metal: a virtual address is the physical one
}

int metal_register_generic_device(struct metal_device *device) { known = device; return 0; }
int metal_device_open(const char *bus_name, const char *dev_name, struct metal_device **device) {
    if (strcmp(bus_name, "generic") || !known || strcmp(known->name, dev_name)) return -1;
    *device = known;
    return 0;
}
struct metal_io_region *metal_device_io_region(struct metal_device *device, unsigned index) {
    return index == 0 ? &device->regions[0] : NULL;
}
