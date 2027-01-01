// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Host stand-in for the part of libmetal the RFdc driver uses. An I/O region is a window of addresses;
// reads and writes through it go to the same bus model as Xil_In32 and Xil_Out32.
#ifndef METAL_DEVICE_H
#define METAL_DEVICE_H
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bus.h"

typedef uintptr_t metal_phys_addr_t;
struct metal_io_region {   // the fields a bare-metal program fills in, named as in libmetal
    void *virt;
    const metal_phys_addr_t *physmap;
    size_t size;
    unsigned long page_shift;
    metal_phys_addr_t page_mask;
};
struct metal_device {
    const char *name;
    unsigned num_regions;
    struct metal_io_region regions[1];
};

enum metal_log_level {
    METAL_LOG_EMERGENCY, METAL_LOG_ALERT, METAL_LOG_CRITICAL, METAL_LOG_ERROR,
    METAL_LOG_WARNING, METAL_LOG_NOTICE, METAL_LOG_INFO, METAL_LOG_DEBUG,
};
extern enum metal_log_level metal_level;   // messages up to this level are printed
#define metal_log(level, ...) ((level) <= metal_level ? (void)printf(__VA_ARGS__) : (void)0)

static inline uint32_t metal_io_read32(struct metal_io_region *io, unsigned long o) { return (uint32_t)bus_read((uintptr_t)io->virt + o, 4); }
static inline uint16_t metal_io_read16(struct metal_io_region *io, unsigned long o) { return (uint16_t)bus_read((uintptr_t)io->virt + o, 2); }
static inline uint8_t  metal_io_read8(struct metal_io_region *io, unsigned long o)  { return (uint8_t)bus_read((uintptr_t)io->virt + o, 1); }
static inline uint64_t metal_io_read64(struct metal_io_region *io, unsigned long o) { return bus_read((uintptr_t)io->virt + o, 8); }
static inline void metal_io_write32(struct metal_io_region *io, unsigned long o, uint32_t v) { bus_write((uintptr_t)io->virt + o, 4, v); }
static inline void metal_io_write16(struct metal_io_region *io, unsigned long o, uint16_t v) { bus_write((uintptr_t)io->virt + o, 2, v); }
static inline void metal_io_write8(struct metal_io_region *io, unsigned long o, uint8_t v)   { bus_write((uintptr_t)io->virt + o, 1, v); }
static inline void metal_io_write64(struct metal_io_region *io, unsigned long o, uint64_t v) { bus_write((uintptr_t)io->virt + o, 8, v); }

void *metal_allocate_memory(unsigned int size);
void metal_io_init(struct metal_io_region *io, void *virt, const metal_phys_addr_t *physmap, size_t size,
                   unsigned page_shift, unsigned int mem_flags, const void *ops);
int metal_register_generic_device(struct metal_device *device);
int metal_device_open(const char *bus_name, const char *dev_name, struct metal_device **device);
struct metal_io_region *metal_device_io_region(struct metal_device *device, unsigned index);

struct metal_init_params { enum metal_log_level log_level; };
#define METAL_INIT_DEFAULTS { .log_level = METAL_LOG_WARNING }
int metal_init(const struct metal_init_params *params);
#endif
