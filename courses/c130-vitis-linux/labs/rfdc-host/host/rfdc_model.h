// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A model of the RF data converter's registers: enough of it for the driver to start tiles, watch
// their state and set their mixers. It has no samples in it.
#ifndef RFDC_MODEL_H
#define RFDC_MODEL_H
#include "xrfdc.h"

typedef struct {
    int clock;         // the reference clock reaches the tile
    int pll_locks;     // and the tile's PLL can lock to it
    int stream_reset;  // the AXI4-Stream reset of the tile is still asserted
} TileWorld;
extern TileWorld world[2][4];   // [XRFDC_ADC_TILE or XRFDC_DAC_TILE][tile]

void rfdc_model_attach(void);   // the state after the bitstream has loaded
double model_nco_hz(u32 Type, u32 Tile, u32 Block, double fs_hz);   // what the mixer really runs at
#endif
