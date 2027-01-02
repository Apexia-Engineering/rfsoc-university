// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "dma_model.h"
#include "bus.h"
#include "memory_model.h"
#include "xaxidma.h"
#include "xparameters.h"
#include <stdio.h>
#include <stdlib.h>

// As in the RF design of course 120: 128-bit memory side, 26-bit length, no scatter-gather, no
// realignment. That design has the receive half only. The send half is here to practise with.
XAxiDma_Config XAxiDma_ConfigTable[] = {
    {.Name = "xlnx,axi-dma-7.1", .BaseAddr = XPAR_XAXIDMA_0_BASEADDR, .HasMm2S = 1, .Mm2SDataWidth = 128, .HasS2Mm = 1,
     .S2MmDataWidth = 128, .Mm2sNumChannels = 1, .S2MmNumChannels = 1, .Mm2SBurstSize = 256, .S2MmBurstSize = 256,
     .AddrWidth = 64, .SgLengthWidth = 26, .IntrId = {0, 0x4059}, .IntrParent = 0xF9010000},
    {.Name = NULL},
};

DmaWorld dma_world;
u8 stream_in[65536], stream_out[65536];
u32 stream_out_bytes;
void (*while_dma_runs)(void);
static u32 reg[2][16];           // [0] memory to stream, [1] stream to memory
static long polls;

static uint64_t model_read(BusBlock *b, uint32_t o, int bytes) {
    (void)b; (void)bytes;
    u32 ch = o >= XAXIDMA_RX_OFFSET, r = o % XAXIDMA_RX_OFFSET;
    if (r == XAXIDMA_SR_OFFSET && !(reg[ch][r / 4] & XAXIDMA_IDLE_MASK) && ++polls > 2000000) {
        fflush(stdout);
        fprintf(stderr, "model: the program has read the DMA's status 2000000 times and is still waiting\n");
        exit(DMA_POLLED_FOREVER);
    }
    return reg[ch][r / 4];
}

static void model_write(BusBlock *b, uint32_t o, int bytes, uint64_t v) {
    (void)b; (void)bytes;
    u32 ch = o >= XAXIDMA_RX_OFFSET, r = o % XAXIDMA_RX_OFFSET;
    u32 *sr = &reg[ch][XAXIDMA_SR_OFFSET / 4];
    if (r == XAXIDMA_CR_OFFSET && (v & XAXIDMA_CR_RESET_MASK)) {
        for (int c = 0; c < 2; c++) { reg[c][0] = 0; reg[c][XAXIDMA_SR_OFFSET / 4] = XAXIDMA_HALTED_MASK; }
        return;
    }
    if (r == XAXIDMA_SR_OFFSET) { *sr &= ~((u32)v & XAXIDMA_IRQ_ALL_MASK); return; }
    reg[ch][r / 4] = (u32)v;
    if (r == XAXIDMA_CR_OFFSET && (v & XAXIDMA_CR_RUNSTOP_MASK)) *sr &= ~XAXIDMA_HALTED_MASK;
    if (r != XAXIDMA_BUFFLEN_OFFSET || (*sr & XAXIDMA_HALTED_MASK)) return;

    *sr &= ~XAXIDMA_IDLE_MASK;      // writing the length starts the transfer
    if (dma_world == DMA_NO_DATA) return;
    if (dma_world == DMA_DECODE_ERROR) { *sr |= XAXIDMA_ERR_DECODE_MASK | XAXIDMA_HALTED_MASK; return; }
    UINTPTR at = reg[ch][XAXIDMA_DESTADDR_OFFSET / 4] | (UINTPTR)reg[ch][XAXIDMA_DESTADDR_MSB_OFFSET / 4] << 32;
    if (while_dma_runs) while_dma_runs();
    if (ch) dma_to_ddr(at, stream_in, (u32)v);
    else { dma_from_ddr(at, stream_out, (u32)v); stream_out_bytes = (u32)v; }
    *sr |= XAXIDMA_IDLE_MASK | XAXIDMA_IRQ_IOC_MASK;
}

static BusBlock dma = {"axi_dma", XPAR_XAXIDMA_0_BASEADDR, 0x1000, model_read, model_write, NULL};
void dma_model_attach(void) { bus_attach(&dma); for (int c = 0; c < 2; c++) reg[c][XAXIDMA_SR_OFFSET / 4] = XAXIDMA_HALTED_MASK; }
