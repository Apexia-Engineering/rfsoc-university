// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The bare-metal program of 130 module 6, for the RF design of course 120. It asks both tiles how they
// are, and tunes ADC_A and DAC_A if they can be tuned.
#include <stdio.h>
#include <string.h>
#include "rf.h"
#include "xparameters.h"

#define TILE 2u   // 226 for the ADCs, 230 for the DACs
#define ADC_A 1u
#define DAC_A 0u

static XRFdc rf;   // about 7 KB, and the default stack has 8: keep it out of main

static void report(const char *name, u32 type) {
    XRFdc_IPStatus s;
    memset(&s, 0, sizeof s);
    XRFdc_GetIPStatus(&rf, &s);
    XRFdc_TileStatus *t = type == XRFDC_ADC_TILE ? &s.ADCTileStatus[TILE] : &s.DACTileStatus[TILE];
    printf("%s tile: state %u, PLL locked %u, waiting for %s\r\n", name, (unsigned)t->TileState,
           (unsigned)t->PLLState, rf_waiting_for(t->TileState));
}

static void tune(const char *name, u32 type, u32 block, double mhz) {
    double got;
    RfStatus r = rf_tune(&rf, type, TILE, block, mhz, &got);
    if (r == RF_OK) printf("%s: asked %.6f MHz, got %.6f MHz\r\n", name, mhz, got);
    else printf("%s: not tuned, reason %d\r\n", name, r);
}

int main(void) {
    printf("\r\n130 module 6\r\n");
    RfStatus r = rf_open(&rf, XPAR_XRFDC_0_BASEADDR);
    if (r != RF_OK) { printf("no converter, reason %d\r\n", r); return 1; }
    report("ADC", XRFDC_ADC_TILE);
    report("DAC", XRFDC_DAC_TILE);
    tune("ADC_A", XRFDC_ADC_TILE, ADC_A, 1300.0);
    tune("DAC_A", XRFDC_DAC_TILE, DAC_A, 1300.0);
    return 0;
}
