// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two views of one memory. The processor works on `cpu_view`, as it would on its caches. The DMA works
// on the DDR behind it. Only cache maintenance moves data between the two, one line at a time.
//
// It is the worst case on purpose: a line that the processor has touched stays cached until the program
// does something about it. On a chip the same line may leave the cache by itself at any moment, which
// hides the mistake on most days.
#ifndef MEMORY_MODEL_H
#define MEMORY_MODEL_H
#include "xil_types.h"

#define ARENA_BYTES 65536
extern u8 cpu_view[ARENA_BYTES];   // what a pointer in the program sees
extern u8 ddr[ARENA_BYTES];        // what the DMA, and everything else outside the processor, sees

extern int eager;   // 1, the worst case: a dropped line is fetched again at once, before the DMA has written
                    // 0, a quiet day: it is fetched when the program reads it, and never earlier

void memory_reset(void);
void program_used(UINTPTR address, u32 bytes);   // quiet days only: these lines are in the cache from now on
void program_wrote(UINTPTR address, u32 bytes);  // dirty, even if the same value was written again: the model
                                                 // finds other writes by itself, because the bytes differ
void dma_to_ddr(UINTPTR address, const u8 *data, u32 bytes);    // the DMA writes memory
void dma_from_ddr(UINTPTR address, u8 *data, u32 bytes);        // the DMA reads memory
#endif
