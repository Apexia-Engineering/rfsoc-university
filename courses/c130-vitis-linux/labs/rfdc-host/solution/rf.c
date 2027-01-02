// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
#include "rf.h"
#include "xil_types.h"
#include <math.h>
#include <string.h>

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

RfStatus rf_ready(XRFdc *rf, u32 type, u32 tile) {
    XRFdc_IPStatus s;
    memset(&s, 0, sizeof s);   // the driver does not write the entries of tiles that are not there
    if (XRFdc_GetIPStatus(rf, &s) != XRFDC_SUCCESS) return RF_REFUSED;
    XRFdc_TileStatus *t = type == XRFDC_ADC_TILE ? &s.ADCTileStatus[tile] : &s.DACTileStatus[tile];
    if (!t->IsEnabled) return RF_NOT_FOUND;
    return t->TileState == XRFDC_STATE_FULL && t->PowerUpState ? RF_OK : RF_TILE_OFF;
}

const char *rf_waiting_for(u32 tile_state) {   // PG269, power-on sequence
    if (tile_state <= 2) return "the converter supplies, or it has been shut down";
    if (tile_state <= 5) return "its analog supplies to settle";
    if (tile_state <= 10) return "a sample clock: is the clock chip programmed?";
    if (tile_state <= 13) return "the ADC's calibration";
    if (tile_state == 14) return "the AXI4-Stream reset to be released";
    return "nothing: it is running";
}

// PG269's sign rule, which keeps the spectrum the right way round. An ADC mixes down, a DAC mixes up,
// and a band in an even Nyquist zone arrives mirrored, which turns the sign once more.
static double sign_for(u32 type, u32 zone) {
    return (type == XRFDC_ADC_TILE ? -1.0 : 1.0) * (zone == XRFDC_EVEN_NYQUIST_ZONE ? -1.0 : 1.0);
}

RfStatus rf_tune(XRFdc *rf, u32 type, u32 tile, u32 block, double mhz, double *got_mhz) {
    *got_mhz = 0;
    RfStatus ready = rf_ready(rf, type, tile);
    if (ready != RF_OK) return ready;   // the driver would say "success" to a tile that is off

    // The zone comes first: XRFdc_SetMixerSettings looks it up while it works out the frequency word.
    double fs = 1000 * (type == XRFDC_ADC_TILE ? rf->ADC_Tile[tile].PLL_Settings.SampleRate
                                               : rf->DAC_Tile[tile].PLL_Settings.SampleRate);
    u32 zone = (int)(mhz / (fs / 2)) % 2 ? XRFDC_EVEN_NYQUIST_ZONE : XRFDC_ODD_NYQUIST_ZONE;
    if (XRFdc_SetNyquistZone(rf, type, tile, block, zone) != XRFDC_SUCCESS) return RF_REFUSED;

    double sign = sign_for(type, zone);
    XRFdc_Mixer_Settings m = {
        .Freq = sign * mhz,
        .EventSource = XRFDC_EVNT_SRC_TILE,
        .MixerType = XRFDC_MIXER_TYPE_FINE,
        .MixerMode = type == XRFDC_ADC_TILE ? XRFDC_MIXER_MODE_R2C : XRFDC_MIXER_MODE_C2R,
        .CoarseMixFreq = XRFDC_COARSE_MIX_OFF,
        .FineMixerScale = XRFDC_MIXER_SCALE_AUTO,
    };
    if (XRFdc_SetMixerSettings(rf, type, tile, block, &m) != XRFDC_SUCCESS) return RF_REFUSED;
    // Until this event the registers hold the new value and the mixer runs with the old one.
    if (XRFdc_UpdateEvent(rf, type, tile, block, XRFDC_EVENT_MIXER) != XRFDC_SUCCESS) return RF_REFUSED;

    XRFdc_Mixer_Settings now;
    if (XRFdc_GetMixerSettings(rf, type, tile, block, &now) != XRFDC_SUCCESS) return RF_REFUSED;
    *got_mhz = sign * now.Freq;
    // One step of the frequency word is fs / 2^48, 17 microhertz. Anything further off is not rounding.
    return fabs(*got_mhz - mhz) < 1e-9 ? RF_OK : RF_NOT_APPLIED;
}
