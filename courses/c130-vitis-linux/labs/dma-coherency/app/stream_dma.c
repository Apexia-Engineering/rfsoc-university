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

// Your work starts here. Both functions drive the DMA correctly, and on a processor without caches they
// would be nearly done. What is missing: the cache, buffers that share a line, and every kind of trouble.

DmaStatus dma_receive(XAxiDma *dma, void *buffer, u32 bytes, u32 timeout_us) {
    (void)timeout_us;
    if (XAxiDma_SimpleTransfer(dma, (UINTPTR)buffer, bytes, XAXIDMA_DEVICE_TO_DMA) != XST_SUCCESS) return DMA_REFUSED;
    while (XAxiDma_Busy(dma, XAXIDMA_DEVICE_TO_DMA)) { }
    return DMA_OK;
}

DmaStatus dma_send(XAxiDma *dma, const void *buffer, u32 bytes, u32 timeout_us) {
    (void)timeout_us;
    if (XAxiDma_SimpleTransfer(dma, (UINTPTR)buffer, bytes, XAXIDMA_DMA_TO_DEVICE) != XST_SUCCESS) return DMA_REFUSED;
    while (XAxiDma_Busy(dma, XAXIDMA_DMA_TO_DEVICE)) { }
    return DMA_OK;
}
