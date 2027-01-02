// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "memory_model.h"
#include "xil_cache.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef CORTEX_R5
#define LINE 32u
#else
#define LINE 64u
#endif

u8 cpu_view[ARENA_BYTES] __attribute__((aligned(4096)));
u8 ddr[ARENA_BYTES];
static u8 synced[ARENA_BYTES];   // the cached lines as they were loaded. Different from cpu_view: dirty
static u8 cached[ARENA_BYTES / 32];
static u8 written[ARENA_BYTES / 32];   // lines that are dirty although their bytes have not changed
int eager = 1;

void memory_reset(void) {
    memset(cpu_view, 0, sizeof cpu_view);
    memset(ddr, 0, sizeof ddr);
    memset(synced, 0, sizeof synced);
    memset(cached, 0, sizeof cached);
    memset(written, 0, sizeof written);
}

static u32 offset_of(UINTPTR address, u32 bytes) {
    UINTPTR o = address - (UINTPTR)cpu_view;
    if (o >= ARENA_BYTES || o + bytes > ARENA_BYTES) { printf("model: address outside the test memory\n"); exit(1); }
    return (u32)o;
}

static int is_dirty(u32 o) { return written[o / LINE] || memcmp(cpu_view + o, synced + o, LINE) != 0; }

static void clean(u32 o) {          // write the line to memory, if the processor changed it
    if (is_dirty(o)) memcpy(ddr + o, cpu_view + o, LINE);
}
static void load(u32 o) {
    memcpy(cpu_view + o, ddr + o, LINE);
    memcpy(synced + o, ddr + o, LINE);
    written[o / LINE] = 0;
}
static void drop(u32 o) {           // forget the line. The next load fetches it from memory
    load(o);
    cached[o / LINE] = 0;
}
void program_used(UINTPTR address, u32 bytes) {
    u32 o = offset_of(address, bytes);
    for (u32 l = o & ~(LINE - 1); l < o + bytes; l += LINE) cached[l / LINE] = 1;
}

void program_wrote(UINTPTR address, u32 bytes) {
    u32 o = offset_of(address, bytes);
    for (u32 l = o & ~(LINE - 1); l < o + bytes; l += LINE) written[l / LINE] = 1;
}

void dma_to_ddr(UINTPTR address, const u8 *data, u32 bytes) {
    u32 o = offset_of(address, bytes);
    memcpy(ddr + o, data, bytes);
    for (u32 l = o & ~(LINE - 1); !eager && l < o + bytes; l += LINE)
        if (!cached[l / LINE]) load(l);   // not in the cache, so the next read will find the new data
}
void dma_from_ddr(UINTPTR address, u8 *data, u32 bytes) { memcpy(data, ddr + offset_of(address, bytes), bytes); }

#ifdef CORTEX_R5
// The R5's two functions differ. Invalidate throws whole lines away, and cleans the partly covered
// lines at either end (AMD, cortexr5/xil_cache.c).
void Xil_DCacheFlushRange(INTPTR adr, u32 len) {
    u32 first = offset_of(adr, len) & ~(LINE - 1), end = offset_of(adr, len) + len;
    for (u32 o = first; len && o < end; o += LINE) { clean(o); drop(o); }
}
void Xil_DCacheInvalidateRange(INTPTR adr, u32 len) {
    u32 start = offset_of(adr, len), end = start + len;
    for (u32 o = start & ~(LINE - 1); len && o < end; o += LINE) {
        if (o < start || o + LINE > end) clean(o);
        drop(o);
    }
}
#else
// The A53 has one function for both: clean the line, then drop it (AMD, ARMv8/64bit/xil_cache.c).
void Xil_DCacheInvalidateRange(INTPTR adr, INTPTR len) {
    u32 first = offset_of(adr, (u32)len) & ~(LINE - 1), end = offset_of(adr, (u32)len) + (u32)len;
    for (u32 o = first; len && o < end; o += LINE) { clean(o); drop(o); }
}
#endif
