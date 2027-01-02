// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Runs the application's stream_dma.c, or the usual mistakes, against the two-view memory.
//   dma_host receive               two blocks in a row into the same buffer
//   dma_host send                  two blocks in a row out of the same buffer
//   dma_host neighbour OFFSET      a buffer that starts OFFSET bytes into a line, with a busy neighbour
//   dma_host length BYTES          a buffer that starts on a line, and is BYTES long
//   dma_host trouble none|decode   the stream never delivers, or the address is not in the DMA's map
//   dma_host mistake KIND [quiet|again]  KIND is none, before, after or both: which cache calls are made.
//                                  The program marks the buffer once, before the first block.
//                                  quiet: nobody wrote to the buffer, and nothing is fetched early
//                                  again: the program marks the buffer before every block
//   dma_host shared OFFSET         both cache calls, but the buffer shares its first and last line
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dma_model.h"
#include "memory_model.h"
#include "stream_dma.h"
#include "xil_cache.h"
#include "xparameters.h"

#define BYTES 1024u
static const char *words[] = {"ok", "not found", "bad buffer", "refused", "failed", "timeout"};
static XAxiDma dma;

static void arrive(u32 first) {   // the next block from the fabric: a counter, so every word is different
    for (u32 i = 0; i < sizeof stream_in / 4; i++) ((u32 *)stream_in)[i] = first + i;
}

static int report(const char *title, const u32 *got, u32 first, u32 count) {
    u32 wrong = 0, from = 0, to = 0;
    for (u32 i = 0; i < count; i++)
        if (got[i] != first + i) { if (!wrong++) from = i; to = i; }
    printf("%-10s %4u of %u words wrong", title, wrong, count);
    if (wrong) printf(", from word %u to %u. Word %u is 0x%08X, should be 0x%08X", from, to, from, got[from], first + from);
    printf("\n");
    return wrong != 0;
}

static void mistake_receive(const char *kind, void *buffer, u32 bytes) {
    int before = !strcmp(kind, "before") || !strcmp(kind, "both"), after = !strcmp(kind, "after") || !strcmp(kind, "both");
    if (before) Xil_DCacheFlushRange((INTPTR)buffer, bytes);
    XAxiDma_SimpleTransfer(&dma, (UINTPTR)buffer, bytes, XAXIDMA_DEVICE_TO_DMA);
    while (XAxiDma_Busy(&dma, XAXIDMA_DEVICE_TO_DMA)) { }
    if (after) Xil_DCacheInvalidateRange((INTPTR)buffer, bytes);
}

static u32 *neighbour, *tail;
static void neighbour_works(void) { (*neighbour)++; (*tail)++; }   // other variables, changed while the DMA runs

int main(int argc, char **argv) {
    const char *what = argc > 1 ? argv[1] : "receive", *arg = argc > 2 ? argv[2] : "";
    setvbuf(stdout, NULL, _IONBF, 0);
    memory_reset();
    dma_model_attach();
    if (dma_open(&dma, XPAR_XAXIDMA_0_BASEADDR) != DMA_OK) { printf("no DMA\n"); return 1; }
    u32 *buffer = (u32 *)(cpu_view + 4096);
    int bad = 0;

    if (!strcmp(what, "receive") || !strcmp(what, "mistake")) {
        int again = argc > 3 && !strcmp(argv[3], "again");
        eager = argc < 4 || again;
        for (u32 block = 1; block <= 2; block++) {
            if (eager && (block == 1 || again)) {
                for (u32 i = 0; i < BYTES / 4; i++) buffer[i] = 0xDEADBEEF;
                program_wrote((UINTPTR)buffer, BYTES);
            }
            arrive(block << 16);
            if (!strcmp(what, "receive")) {
                DmaStatus s = dma_receive(&dma, buffer, BYTES, 1000);
                if (s != DMA_OK) { printf("dma_receive: %s\n", words[s]); return 1; }
            } else mistake_receive(arg, buffer, BYTES);
            bad |= report(block == 1 ? "block 1" : "block 2", buffer, block << 16, BYTES / 4);
            program_used((UINTPTR)buffer, BYTES);
        }
        return bad;
    }
    if (!strcmp(what, "send")) {
        for (u32 block = 1; block <= 2; block++) {
            for (u32 i = 0; i < BYTES / 4; i++) buffer[i] = (block << 16) + i;
            DmaStatus s = dma_send(&dma, buffer, BYTES, 1000);
            if (s != DMA_OK) { printf("dma_send: %s\n", words[s]); return 1; }
            bad |= report(block == 1 ? "sent 1" : "sent 2", (u32 *)stream_out, block << 16, BYTES / 4);
        }
        return bad;
    }
    if (!strcmp(what, "neighbour") || !strcmp(what, "shared")) {
        u32 offset = (u32)atoi(arg);
        u32 *shifted = (u32 *)(cpu_view + 4096 + offset);
        neighbour = shifted - 1;                                  // the words just before and after
        tail = shifted + BYTES / 4;
        while_dma_runs = neighbour_works;
        arrive(1 << 16);
        if (!strcmp(what, "shared")) mistake_receive("both", shifted, BYTES);
        else {
            DmaStatus s = dma_receive(&dma, shifted, BYTES, 1000);
            if (s != DMA_OK) { printf("dma_receive: %s\n", words[s]); return 1; }
        }
        bad = report("block 1", shifted, 1 << 16, BYTES / 4);
        if (bad) {
            printf("wrong words:");
            for (u32 i = 0; i < BYTES / 4; i++) if (shifted[i] != (1u << 16) + i) printf(" %u", i);
            printf("\n");
        }
        return bad;
    }
    if (!strcmp(what, "length")) {
        arrive(1 << 16);
        u32 bytes = (u32)atoi(arg);
        printf("dma_receive: %s\n", words[dma_receive(&dma, buffer, bytes, 1000)]);
        printf("dma_send: %s\n", words[dma_send(&dma, buffer, bytes, 1000)]);
        return 0;
    }
    if (!strcmp(what, "trouble")) {
        dma_world = !strcmp(arg, "decode") ? DMA_DECODE_ERROR : DMA_NO_DATA;
        printf("dma_receive: %s\n", words[dma_receive(&dma, buffer, BYTES, 1000)]);
        return 0;
    }
    return 2;
}
