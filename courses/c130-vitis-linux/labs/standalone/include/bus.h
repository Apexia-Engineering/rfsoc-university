// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A small model of memory-mapped I/O, so that AMD's real drivers can run on a laptop.
#ifndef C130_BUS_H
#define C130_BUS_H
#include <stddef.h>
#include <stdint.h>

typedef struct BusBlock {
    const char *name;
    uint64_t base;
    uint64_t size;
    uint64_t (*read)(struct BusBlock *b, uint32_t offset, int bytes);
    void (*write)(struct BusBlock *b, uint32_t offset, int bytes, uint64_t value);
    void *state;
} BusBlock;

void bus_attach(BusBlock *block);
uint64_t bus_read(uint64_t addr, int bytes);
void bus_write(uint64_t addr, int bytes, uint64_t value);

extern int bus_trace;   // 1: print every access, the way an ILA on the bus would show it
extern long bus_reads;  // how many accesses so far
extern long bus_writes;

// Exit codes the models use, so that a test can tell the failures apart.
#define BUS_NOBODY 97   // no block at this address. On the chip: an abort, or a processor that waits forever
#define BUS_ASSERT 99   // a driver's Xil_Assert failed. On the chip: an endless loop, with no message
#endif
