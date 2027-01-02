// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The bare-metal program of 130 module 4, for the loopback design in ../dma-loop-vivado: what goes out
// of the DMA comes back into it through a FIFO. It tests stream_dma.c, and then it makes every mistake
// of the lesson on purpose and counts what each of them costs on the real chip.
#include <string.h>
#include "stream_dma.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xparameters.h"

#define WORDS 4096u                 // 16 KB. The FIFO in the design holds 64 KB
#define BYTES (WORDS * 4u)
#define ROUNDS 20u
static u32 out[WORDS] DMA_BUFFER;
static u32 in[WORDS] DMA_BUFFER;
static XAxiDma dma;

static u32 count_wrong(u32 first) {
    u32 wrong = 0;
    for (u32 i = 0; i < WORDS; i++) wrong += in[i] != first + i;
    return wrong;
}

static DmaStatus send_block(u32 first) {
    for (u32 i = 0; i < WORDS; i++) out[i] = first + i;
    return dma_send(&dma, out, BYTES, 1000);
}

int main(void) {
    xil_printf("\n130 module 4\n");
    DmaStatus s = dma_open(&dma, XPAR_XAXIDMA_0_BASEADDR);
    if (s != DMA_OK) { xil_printf("no DMA, reason %d\n", s); return 1; }

    for (u32 round = 1; round <= ROUNDS; round++) {
        memset(in, 0xEE, BYTES);
        if (send_block(round << 16) != DMA_OK || (s = dma_receive(&dma, in, BYTES, 1000)) != DMA_OK) {
            xil_printf("round %d: reason %d\n", (int)round, s);
            return 1;
        }
        u32 wrong = count_wrong(round << 16);
        if (wrong) { xil_printf("round %d: %d words wrong\n", (int)round, (int)wrong); return 1; }
    }
    xil_printf("stream_dma: %d rounds, no wrong word\n", (int)ROUNDS);

    static const char *name[] = {"none  ", "before", "after ", "both  "};
    for (u32 kind = 0; kind < 4; kind++) {
        u32 bad_rounds = 0, worst = 0;
        for (u32 round = 1; round <= ROUNDS; round++) {
            memset(in, 0xEE, BYTES);
            send_block(round << 16);
            if (kind & 1) Xil_DCacheFlushRange((INTPTR)in, BYTES);
            XAxiDma_SimpleTransfer(&dma, (UINTPTR)in, BYTES, XAXIDMA_DEVICE_TO_DMA);
            while (XAxiDma_Busy(&dma, XAXIDMA_DEVICE_TO_DMA)) { }
            if (kind & 2) Xil_DCacheInvalidateRange((INTPTR)in, BYTES);
            u32 wrong = count_wrong(round << 16);
            bad_rounds += wrong != 0;
            if (wrong > worst) worst = wrong;
        }
        xil_printf("cache calls %s: %d of %d rounds bad, at worst %d of %d words\n", name[kind], (int)bad_rounds,
                   (int)ROUNDS, (int)worst, (int)WORDS);
    }
    return 0;
}
