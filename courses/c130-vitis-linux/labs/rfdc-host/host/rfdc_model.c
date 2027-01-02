// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
#include "rfdc_model.h"
#include "bus.h"
#include "xparameters.h"

static u32 reg[XRFDC_REGION_SIZE / 4];
static s64 nco_used[2][4][4];               // the frequency word each mixer is running with
TileWorld world[2][4];

#define R(offset) reg[(offset) / 4]

// How far does the start-up state machine of a tile get? The state numbers are PG269's.
static void restart(u32 type, u32 tile) {
    u32 ctrl = XRFDC_CTRL_STS_BASE(type, tile);
    u32 end = R(ctrl + XRFDC_RESTART_STATE_OFFSET) & 0xF;
    TileWorld *w = &world[type][tile];
    u32 state = end;
    if (state > 6 && !w->clock) state = 6;
    else if (state > 7 && !w->pll_locks) state = 7;
    else if (state > 14 && w->stream_reset) state = 14;
    R(ctrl + XRFDC_CURRENT_STATE_OFFSET) = state;
    R(ctrl + XRFDC_STATUS_OFFSET) = (state == 15 ? XRFDC_PWR_UP_STAT_MASK : 0) | (state > 7 ? XRFDC_PLL_LOCKED_MASK : 0);
    R(ctrl + XRFDC_RESTART_OFFSET) = state == end ? 0 : 1;   // the bit clears when the sequence is done
}

static void take_nco(u32 type, u32 tile, u32 block) {   // an update event: the mixer takes its new word
    u32 b = XRFDC_BLOCK_BASE(type, tile, block);
    u64 w = (u64)R(b + XRFDC_ADC_NCO_FQWD_UPP_OFFSET) << 32 | (u64)R(b + XRFDC_ADC_NCO_FQWD_MID_OFFSET) << 16 |
            R(b + XRFDC_ADC_NCO_FQWD_LOW_OFFSET);
    nco_used[type][tile][block] = (s64)(w << 16) >> 16;  // 48 bits, signed
}

static uint64_t model_read(BusBlock *bus, uint32_t o, int bytes) {
    (void)bus; (void)bytes;
    return R(o);
}

static void model_write(BusBlock *bus, uint32_t o, int bytes, uint64_t v) {
    (void)bus; (void)bytes;
    R(o) = (u32)v;
    for (u32 type = 0; type < 2; type++)
        for (u32 tile = 0; tile < 4; tile++) {
            if (o == XRFDC_CTRL_STS_BASE(type, tile) + XRFDC_RESTART_OFFSET && (v & 1)) restart(type, tile);
            u32 hscom = XRFDC_DRP_BASE(type, tile) + XRFDC_HSCOM_ADDR;
            for (u32 block = 0; block < 4; block++) {
                u32 b = XRFDC_BLOCK_BASE(type, tile, block);
                u32 source = R(b + XRFDC_NCO_UPDT_OFFSET) & XRFDC_NCO_UPDT_MODE_MASK;
                u32 dyn = type == XRFDC_ADC_TILE ? XRFDC_ADC_UPDATE_DYN_OFFSET : XRFDC_DAC_UPDATE_DYN_OFFSET;
                if (o == b + dyn && (v & (XRFDC_UPDT_EVNT_SLICE_MASK | XRFDC_UPDT_EVNT_NCO_MASK))) take_nco(type, tile, block);
                if (o == hscom + XRFDC_HSCOM_UPDT_DYN_OFFSET && source == XRFDC_EVNT_SRC_TILE) take_nco(type, tile, block);
            }
        }
}

// Four bits per tile: the analog paths in the low half of the word, the digital ones in the high half.
static u32 paths(u32 tile, u32 mask) { return mask << 4 * tile | mask << (XRFDC_DIGITAL_PATH_ENABLED_SHIFT + 4 * tile); }

static BusBlock rfdc = {"rfdc", XPAR_XRFDC_0_BASEADDR, XRFDC_REGION_SIZE, model_read, model_write, NULL};

void rfdc_model_attach(void) {
    bus_attach(&rfdc);
    // These three say what the IP was built with. They never change, whatever state a tile is in.
    R(XRFDC_TILES_ENABLED_OFFSET) = 1u << 2 | 1u << (2 + XRFDC_DAC_TILES_ENABLED_SHIFT);
    R(XRFDC_ADC_PATHS_ENABLED_OFFSET) = paths(2, 0x5);   // a fast ADC is made of two halves: 0 and 1, 2 and 3
    R(XRFDC_DAC_PATHS_ENABLED_OFFSET) = paths(2, 0x1);
    for (u32 type = 0; type < 2; type++) {
        world[type][2] = (TileWorld){.clock = 1, .pll_locks = 1, .stream_reset = 0};
        R(XRFDC_DRP_BASE(type, 2) + XRFDC_HSCOM_ADDR + XRFDC_PLL_DIVIDER0) = XRFDC_PLL_DIVIDER0_MODE_MASK;  // PLL in use
        R(XRFDC_CTRL_STS_BASE(type, 2) + XRFDC_RESTART_STATE_OFFSET) = 0x000F;
    }
}

double model_nco_hz(u32 Type, u32 Tile, u32 Block, double fs_hz) {
    return (double)nco_used[Type][Tile][Block] * fs_hz / 281474976710656.0;   // 2^48
}
