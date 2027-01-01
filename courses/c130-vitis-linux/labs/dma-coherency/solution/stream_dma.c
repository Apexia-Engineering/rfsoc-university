// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "stream_dma.h"
#include "sleep.h"
#include "xil_cache.h"
#include "xstatus.h"

DmaStatus dma_open(XAxiDma *dma, UINTPTR base) {
    XAxiDma_Config *cfg = XAxiDma_LookupConfig(base);
    if (!cfg || XAxiDma_CfgInitialize(dma, cfg) != XST_SUCCESS || XAxiDma_HasSg(dma)) return DMA_NOT_FOUND;
    XAxiDma_IntrDisable(dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DEVICE_TO_DMA);
    XAxiDma_IntrDisable(dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DMA_TO_DEVICE);
    return DMA_OK;
}

static int on_lines(const void *buffer, u32 bytes) {
    return bytes && ((UINTPTR)buffer | bytes) % CACHE_LINE == 0;
}

// Direction 0 is memory to stream, 1 is stream to memory: the driver's own numbers.
static DmaStatus finish(XAxiDma *dma, int direction, u32 timeout_us) {
    UINTPTR channel = dma->RegBase + (UINTPTR)(XAXIDMA_RX_OFFSET * direction);
    for (u32 waited = 0; ; waited++) {
        u32 status = XAxiDma_ReadReg(channel, XAXIDMA_SR_OFFSET);
        if (status & XAXIDMA_ERR_ALL_MASK) return DMA_FAILED;   // it has stopped and will never be idle
        if (status & XAXIDMA_IDLE_MASK) return DMA_OK;
        if (waited >= timeout_us) return DMA_TIMEOUT;
        usleep(1);
    }
}

DmaStatus dma_receive(XAxiDma *dma, void *buffer, u32 bytes, u32 timeout_us) {
    if (!on_lines(buffer, bytes)) return DMA_BAD_BUFFER;
    // Before: no changed line may be left that could be written back on top of the new data.
    Xil_DCacheFlushRange((INTPTR)buffer, bytes);
    if (XAxiDma_SimpleTransfer(dma, (UINTPTR)buffer, bytes, XAXIDMA_DEVICE_TO_DMA) != XST_SUCCESS) return DMA_REFUSED;
    DmaStatus s = finish(dma, XAXIDMA_DEVICE_TO_DMA, timeout_us);
    // After: drop what the processor may have fetched ahead of time while the DMA was writing.
    Xil_DCacheInvalidateRange((INTPTR)buffer, bytes);
    return s;
}

DmaStatus dma_send(XAxiDma *dma, const void *buffer, u32 bytes, u32 timeout_us) {
    if (!on_lines(buffer, bytes)) return DMA_BAD_BUFFER;
    Xil_DCacheFlushRange((INTPTR)buffer, bytes);   // the DMA reads memory, so the data has to be there
    if (XAxiDma_SimpleTransfer(dma, (UINTPTR)buffer, bytes, XAXIDMA_DMA_TO_DEVICE) != XST_SUCCESS) return DMA_REFUSED;
    return finish(dma, XAXIDMA_DMA_TO_DEVICE, timeout_us);
}
