// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The three things a program does with the RF data converter before it trusts a sample.
#ifndef RF_H
#define RF_H
#include "xrfdc.h"

typedef enum { RF_OK = 0, RF_NOT_FOUND, RF_TILE_OFF, RF_REFUSED, RF_NOT_APPLIED } RfStatus;

/** Find the converter at this address and start the driver. */
RfStatus rf_open(XRFdc *rf, UINTPTR base);

/** Is this tile really running? RF_OK only when its start-up sequence has reached the end. */
RfStatus rf_ready(XRFdc *rf, u32 type, u32 tile);

/** What the tile is waiting for, in words. */
const char *rf_waiting_for(u32 tile_state);

/** Set a fine mixer, make it take the new value, and report what the hardware holds.
 *  mhz is the frequency to put at the centre: the function knows that an ADC mixes down. */
RfStatus rf_tune(XRFdc *rf, u32 type, u32 tile, u32 block, double mhz, double *got_mhz);

#endif
