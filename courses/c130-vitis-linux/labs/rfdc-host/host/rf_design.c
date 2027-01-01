// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The configuration table of the RF design of course 120. On the board the BSP generator makes this
// table from the XSA. Tile 2 is tile 226 for the ADCs (block 0 is ADC_B, block 1 is ADC_A) and tile
// 230 for the DACs (block 0 is DAC_A).
#include "xparameters.h"
#include "xrfdc.h"

// The PLL of each tile turns the board's 491.52 MHz into 4915.2 MHz: 491.52 x 20 / 2.
#define CLOCKS .Enable = 1, .PLLEnable = 1, .SamplingRate = 4.9152, .RefClkFreq = 491.52, .FabClkFreq = 307.2, \
               .FeedbackDiv = 20, .OutputDiv = 2, .RefClkDiv = 1

XRFdc_Config XRFdc_ConfigTable[] = {
    {
        .Name = "xlnx,usp-rf-data-converter-2.6",
        .BaseAddr = XPAR_XRFDC_0_BASEADDR,
        .ADCType = 1,           // two fast ADCs per tile
        .IPType = XRFDC_GEN3,
        .ADCTile_Config[2] = {
            CLOCKS, .MaxSampleRate = 5.0, .NumSlices = 2,
            .ADCBlock_Analog_Config[0] = {1, 0}, .ADCBlock_Analog_Config[2] = {1, 0},
            .ADCBlock_Digital_Config[0] = {.DataWidth = 1, .DecimationMode = 16, .FifoEnable = 1, .MixerType = 2},
            .ADCBlock_Digital_Config[2] = {.DataWidth = 1, .DecimationMode = 16, .FifoEnable = 1, .MixerType = 2},
        },
        .DACTile_Config[2] = {
            CLOCKS, .MaxSampleRate = 9.85, .NumSlices = 2,
            .DACBlock_Analog_Config[0] = {1, 1, 0, 0},
            .DACBlock_Digital_Config[0] = {.DataWidth = 2, .InterpolationMode = 16, .FifoEnable = 1, .MixerType = 2},
        },
    },
    {.Name = NULL},
};
