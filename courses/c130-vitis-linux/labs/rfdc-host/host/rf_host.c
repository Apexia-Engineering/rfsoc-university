// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Runs the application's rf.c against the register model, in a world you choose.
//   rf_host status [no-clock|no-lock|reset|off]
//   rf_host missing                      is ADC tile 1 running? This design does not have one
//   rf_host tune adc|dac MHZ [off]
//   rf_host naive adc|dac MHZ [off]      the driver calls alone, with no check before or after
//   rf_host late-zone MHZ                DAC: set the mixer first and the Nyquist zone afterwards
//   rf_host float MHZ                    the same request, after a trip through a 32-bit float
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rf.h"
#include "rfdc_model.h"
#include "xparameters.h"

static const char *words[] = {"ok", "not found", "the tile is not running", "the driver refused", "not applied"};

static void start(XRFdc *rf, const char *how) {
    rfdc_model_attach();
    TileWorld *adc = &world[XRFDC_ADC_TILE][2];
    if (!strcmp(how, "no-clock")) adc->clock = 0;
    if (!strcmp(how, "no-lock")) adc->pll_locks = 0;
    if (!strcmp(how, "reset")) adc->stream_reset = 1;
    if (rf_open(rf, XPAR_XRFDC_0_BASEADDR) != RF_OK) { printf("rf_open failed\n"); exit(1); }
    metal_level = METAL_LOG_ERROR;
    for (u32 type = 0; type < 2; type++) {
        u32 s = XRFdc_StartUp(rf, type, 2);
        if (s != XRFDC_SUCCESS) printf("XRFdc_StartUp returned %u after %.1f s\n", s, slept_us / 1e6);
    }
    if (!strcmp(how, "off"))
        for (u32 type = 0; type < 2; type++) XRFdc_Shutdown(rf, type, 2);
}

// What any earlier function leaves on the stack. Here it is the worst it can be: fifteens, which a tile
// that runs would show as well.
__attribute__((noinline)) static void leave_fifteens(void) {
    volatile u32 junk[1024];
    for (u32 i = 0; i < 1024; i++) junk[i] = 15;
    (void)junk[0];
}

int main(int argc, char **argv) {
    static XRFdc rf;
    const char *what = argc > 1 ? argv[1] : "status";
    setvbuf(stdout, NULL, _IONBF, 0);
    if (!strcmp(what, "status")) {
        start(&rf, argc > 2 ? argv[2] : "");
        XRFdc_IPStatus s;
        memset(&s, 0, sizeof s);
        XRFdc_GetIPStatus(&rf, &s);
        for (u32 type = 0; type < 2; type++) {
            XRFdc_TileStatus *t = type ? &s.DACTileStatus[2] : &s.ADCTileStatus[2];
            printf("%s tile 2: state %u, powered up %u, PLL locked %u. Waiting for %s\n", type ? "DAC" : "ADC",
                   t->TileState, t->PowerUpState, t->PLLState, rf_waiting_for(t->TileState));
        }
        return rf_ready(&rf, XRFDC_ADC_TILE, 2) != RF_OK || rf_ready(&rf, XRFDC_DAC_TILE, 2) != RF_OK;
    }
    if (!strcmp(what, "missing")) {
        start(&rf, "");
        leave_fifteens();
        printf("ADC tile 1: %s\n", words[rf_ready(&rf, XRFDC_ADC_TILE, 1)]);
        return 0;
    }
    if (!strcmp(what, "late-zone") || !strcmp(what, "float")) {
        double mhz = argc > 2 ? atof(argv[2]) : 3500, got = 0;
        start(&rf, "");
        if (!strcmp(what, "float")) {
            volatile float carried = (float)mhz;   // one variable of the wrong type is enough
            rf_tune(&rf, XRFDC_DAC_TILE, 2, 0, carried, &got);
            printf("asked %.12f MHz\ngot   %.12f MHz\n", mhz, got);
            return 0;
        }
        XRFdc_Mixer_Settings m = {.Freq = -mhz, .EventSource = XRFDC_EVNT_SRC_TILE, .MixerMode = XRFDC_MIXER_MODE_C2R,
                                  .MixerType = XRFDC_MIXER_TYPE_FINE};
        XRFdc_SetMixerSettings(&rf, XRFDC_DAC_TILE, 2, 0, &m);
        XRFdc_UpdateEvent(&rf, XRFDC_DAC_TILE, 2, 0, XRFDC_EVENT_MIXER);
        XRFdc_SetNyquistZone(&rf, XRFDC_DAC_TILE, 2, 0, XRFDC_EVEN_NYQUIST_ZONE);
        XRFdc_GetMixerSettings(&rf, XRFDC_DAC_TILE, 2, 0, &m);
        printf("set %.1f MHz, then the zone. Readback %.1f MHz, the mixer runs at %+.1f MHz\n", -mhz, m.Freq,
               model_nco_hz(XRFDC_DAC_TILE, 2, 0, 4915.2e6) / 1e6);
        return 0;
    }
    if (argc < 4) return 2;
    u32 type = !strcmp(argv[2], "dac") ? XRFDC_DAC_TILE : XRFDC_ADC_TILE;
    u32 block = type == XRFDC_ADC_TILE ? 1 : 0;   // ADC_A and DAC_A
    double mhz = atof(argv[3]), got = 0;
    start(&rf, argc > 4 ? argv[4] : "");
    if (!strcmp(what, "naive")) {
        XRFdc_Mixer_Settings m = {.Freq = type == XRFDC_ADC_TILE ? -mhz : mhz, .EventSource = XRFDC_EVNT_SRC_TILE,
                                  .MixerMode = type == XRFDC_ADC_TILE ? XRFDC_MIXER_MODE_R2C : XRFDC_MIXER_MODE_C2R,
                                  .MixerType = XRFDC_MIXER_TYPE_FINE};
        printf("XRFdc_SetMixerSettings returned %u\n", XRFdc_SetMixerSettings(&rf, type, 2, block, &m));
        XRFdc_GetMixerSettings(&rf, type, 2, block, &m);
        printf("XRFdc_GetMixerSettings says %.12f MHz\n", m.Freq);
    } else {
        RfStatus r = rf_tune(&rf, type, 2, block, mhz, &got);
        printf("rf_tune: %s\n", words[r]);
        printf("asked %.12f MHz\ngot   %.12f MHz\n", mhz, got);
    }
    printf("the mixer runs at %.12f MHz\n", model_nco_hz(type, 2, type == XRFDC_ADC_TILE ? 2 : 0, 4915.2e6) / 1e6);
    return 0;
}
