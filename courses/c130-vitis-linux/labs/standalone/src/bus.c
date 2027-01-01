// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "bus.h"
#include <stdio.h>
#include <stdlib.h>

#define MAX_BLOCKS 16
static BusBlock *blocks[MAX_BLOCKS];
static int count;
int bus_trace;
long bus_reads, bus_writes;

void bus_attach(BusBlock *block) {
    if (count == MAX_BLOCKS) { fprintf(stderr, "bus: too many blocks\n"); exit(1); }
    blocks[count++] = block;
}

static BusBlock *find(uint64_t addr, int bytes, const char *what) {
    for (int i = 0; i < count; i++)
        if (addr >= blocks[i]->base && addr + bytes <= blocks[i]->base + blocks[i]->size) return blocks[i];
    fflush(stdout);
    fprintf(stderr, "bus: %s at 0x%llX, and no block answers there\n", what, (unsigned long long)addr);
    exit(BUS_NOBODY);
}

uint64_t bus_read(uint64_t addr, int bytes) {
    BusBlock *b = find(addr, bytes, "read");
    uint64_t v = b->read(b, (uint32_t)(addr - b->base), bytes);
    bus_reads++;
    if (bus_trace) printf("bus: read  0x%08llX -> 0x%08llX  %s\n", (unsigned long long)addr, (unsigned long long)v, b->name);
    return v;
}

void bus_write(uint64_t addr, int bytes, uint64_t value) {
    BusBlock *b = find(addr, bytes, "write");
    bus_writes++;
    if (bus_trace) printf("bus: write 0x%08llX <- 0x%08llX  %s\n", (unsigned long long)addr, (unsigned long long)value, b->name);
    b->write(b, (uint32_t)(addr - b->base), bytes, value);
}
