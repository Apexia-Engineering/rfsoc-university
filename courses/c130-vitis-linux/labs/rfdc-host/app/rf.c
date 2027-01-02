// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "rf.h"
#include "xil_types.h"

// Bare metal has no operating system to ask for devices, so the program describes this one itself.
static metal_phys_addr_t where;
static struct metal_device converter = {
    .num_regions = 1,
    .regions = {{.physmap = &where, .size = XRFDC_REGION_SIZE, .page_shift = (unsigned)-1, .page_mask = (unsigned)-1}},
};

RfStatus rf_open(XRFdc *rf, UINTPTR base) {
    struct metal_init_params params = METAL_INIT_DEFAULTS;
    struct metal_device *device = &converter;
    if (metal_init(&params)) return RF_REFUSED;
    XRFdc_Config *cfg = XRFdc_LookupConfig(base);
    if (!cfg) return RF_NOT_FOUND;
    where = cfg->BaseAddr;
    converter.name = cfg->Name;
    converter.regions[0].virt = (void *)cfg->BaseAddr;
    if (XRFdc_RegisterMetal(rf, 0, &device) != XRFDC_SUCCESS) return RF_REFUSED;
    return XRFdc_CfgInitialize(rf, cfg) == XRFDC_SUCCESS ? RF_OK : RF_REFUSED;
}

// Your work starts here. The two functions below compile, and the driver calls in them are right as far
// as they go. Both of them trust an answer that means less than it seems to. The tests say where.

RfStatus rf_ready(XRFdc *rf, u32 type, u32 tile) {
    return XRFdc_CheckTileEnabled(rf, type, tile) == XRFDC_SUCCESS ? RF_OK : RF_NOT_FOUND;
}

const char *rf_waiting_for(u32 tile_state) {   // PG269, power-on sequence
    if (tile_state <= 2) return "the converter supplies, or it has been shut down";
    if (tile_state <= 5) return "its analog supplies to settle";
    if (tile_state <= 10) return "a sample clock: is the clock chip programmed?";
    if (tile_state <= 13) return "the ADC's calibration";
    if (tile_state == 14) return "the AXI4-Stream reset to be released";
    return "nothing: it is running";
}

RfStatus rf_tune(XRFdc *rf, u32 type, u32 tile, u32 block, double mhz, double *got_mhz) {
    XRFdc_Mixer_Settings m = {
        .Freq = mhz,
        .EventSource = XRFDC_EVNT_SRC_TILE,
        .MixerType = XRFDC_MIXER_TYPE_FINE,
        .MixerMode = type == XRFDC_ADC_TILE ? XRFDC_MIXER_MODE_R2C : XRFDC_MIXER_MODE_C2R,
        .CoarseMixFreq = XRFDC_COARSE_MIX_OFF,
        .FineMixerScale = XRFDC_MIXER_SCALE_AUTO,
    };
    if (XRFdc_SetMixerSettings(rf, type, tile, block, &m) != XRFDC_SUCCESS) return RF_REFUSED;
    *got_mhz = mhz;
    return RF_OK;
}
