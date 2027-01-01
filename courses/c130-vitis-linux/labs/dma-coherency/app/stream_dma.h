// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Move blocks between memory and a stream with an AXI DMA, without losing data to the cache.
#ifndef STREAM_DMA_H
#define STREAM_DMA_H
#include "xaxidma.h"

#define CACHE_LINE 64u   // bytes. 32 on the R5, where a multiple of 64 is right as well

typedef enum {
    DMA_OK = 0,
    DMA_NOT_FOUND,   // no DMA at that address, or it is not in simple mode
    DMA_BAD_BUFFER,  // the buffer does not start and end on a cache line
    DMA_REFUSED,     // the driver did not accept the transfer
    DMA_FAILED,      // the DMA stopped with an error
    DMA_TIMEOUT,     // the stream did not deliver, or did not accept, in time
} DmaStatus;

/** Put this in front of every buffer a DMA will touch. */
#define DMA_BUFFER __attribute__((aligned(CACHE_LINE)))

DmaStatus dma_open(XAxiDma *dma, UINTPTR base);

/** Fill `buffer` from the stream. When this returns DMA_OK, a pointer sees what arrived. */
DmaStatus dma_receive(XAxiDma *dma, void *buffer, u32 bytes, u32 timeout_us);

/** Send `buffer` to the stream: everything the program has written to it so far. */
DmaStatus dma_send(XAxiDma *dma, const void *buffer, u32 bytes, u32 timeout_us);

#endif
