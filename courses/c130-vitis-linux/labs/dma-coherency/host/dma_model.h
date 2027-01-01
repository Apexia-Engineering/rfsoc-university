// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A model of the AXI DMA's registers in simple mode (AMD PG021), with a stream at each end.
#ifndef DMA_MODEL_H
#define DMA_MODEL_H
#include "xil_types.h"

typedef enum { DMA_HEALTHY, DMA_NO_DATA, DMA_DECODE_ERROR } DmaWorld;
extern DmaWorld dma_world;
extern u8 stream_in[65536];      // what arrives from the fabric on the next receive
extern u8 stream_out[65536];     // what the fabric got from the last send
extern u32 stream_out_bytes;
extern void (*while_dma_runs)(void);   // what else happens in the program during a transfer

void dma_model_attach(void);
#define DMA_POLLED_FOREVER 96    // exit code: the program would still be waiting
#endif
