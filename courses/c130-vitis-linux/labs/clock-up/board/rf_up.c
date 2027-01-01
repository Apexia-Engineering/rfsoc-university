/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * After the clock chips: start the converter tiles and, if the design is built for it, align them.
 *
 *   rf_up              restart every tile, wait for state 15
 *   rf_up --mts        the same, then multi-tile sync for the tiles of the RFSoC 4x2
 *   rf_up --mts 112    with an ADC target latency (201 module 3 says how to choose it)
 *
 * For Linux, with AMD's rfdc driver and libmetal (module 6):
 *   cc -O2 -I<rfdc>/src -o rf_up board/rf_up.c <rfdc>/src/xrfdc*.c -lmetal
 * Compiled against AMD's headers for this course. Not yet run on a board.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "xrfdc.h"

#define TILES		0x5u	/* tiles 0 and 2 of each kind: 224, 226 and 228, 230 */
#define REF_TILE	2u	/* the tile that hands its clock on. Check it in your IP settings */

/* State 15 on every enabled tile, or a list of those that are not there yet. */
static int wait_tiles(XRFdc *rf, unsigned timeout_ms)
{
	XRFdc_IPStatus st;

	memset(&st, 0, sizeof st);	/* the driver does not write the entries of tiles that are not there */
	for (unsigned t = 0;; t += 10) {
		unsigned late = 0;

		if (XRFdc_GetIPStatus(rf, &st) != XRFDC_SUCCESS)
			return -1;
		for (unsigned i = 0; i < 4; i++) {
			late += st.ADCTileStatus[i].IsEnabled && st.ADCTileStatus[i].TileState != 15;
			late += st.DACTileStatus[i].IsEnabled && st.DACTileStatus[i].TileState != 15;
		}
		if (!late) {
			printf("tiles ready after %u ms\n", t);
			return 0;
		}
		if (t >= timeout_ms)
			break;
		usleep(10000);
	}
	for (unsigned i = 0; i < 4; i++) {
		if (st.ADCTileStatus[i].IsEnabled && st.ADCTileStatus[i].TileState != 15)
			printf("ADC tile %u: stopped in state %u\n", 224 + i, st.ADCTileStatus[i].TileState);
		if (st.DACTileStatus[i].IsEnabled && st.DACTileStatus[i].TileState != 15)
			printf("DAC tile %u: stopped in state %u\n", 228 + i, st.DACTileStatus[i].TileState);
	}
	printf("6: no clock at the tile. 7 to 10: its PLL does not lock. 14: the stream reset is still held\n");
	return -1;
}

static int sync_tiles(XRFdc *rf, u32 type, int target)
{
	XRFdc_MultiConverter_Sync_Config cfg;
	u32 r;

	/* A fresh configuration every time. Old codes in it lead to a wrong window (201 module 3). */
	XRFdc_MultiConverter_Init(&cfg, NULL, NULL, REF_TILE);
	cfg.Tiles = TILES;
	cfg.Target_Latency = target;
	r = XRFdc_MultiConverter_Sync(rf, type, &cfg);
	printf("%s sync: code %u\n", type == XRFDC_ADC_TILE ? "ADC" : "DAC", r);
	for (unsigned i = 0; i < 4; i++)
		if (TILES >> i & 1)
			printf("  tile %u: latency %d, offset %d, T1 code %d\n", i, cfg.Latency[i], cfg.Offset[i],
			       cfg.DTC_Set_T1.DTC_Code[i]);
	return r == XRFDC_MTS_OK ? 0 : -1;
}

int main(int argc, char **argv)
{
	static XRFdc rf;
	struct metal_init_params params = METAL_INIT_DEFAULTS;
	struct metal_device *dev;
	XRFdc_Config *config;
	int mts = argc > 1 && !strcmp(argv[1], "--mts");

	if (metal_init(&params))
		return 1;
	config = XRFdc_LookupConfig(0);		/* reads param-list from the device tree */
	if (!config || XRFdc_RegisterMetal(&rf, 0, &dev) != XRFDC_SUCCESS ||
	    XRFdc_CfgInitialize(&rf, config) != XRFDC_SUCCESS) {
		fprintf(stderr, "no RF data converter: is the PL loaded, and is its node in the device tree?\n");
		return 1;
	}
	/* The tiles started when the PL was loaded, and there was no clock then. Start them again. */
	if (XRFdc_StartUp(&rf, XRFDC_ADC_TILE, XRFDC_SELECT_ALL_TILES) != XRFDC_SUCCESS ||
	    XRFdc_StartUp(&rf, XRFDC_DAC_TILE, XRFDC_SELECT_ALL_TILES) != XRFDC_SUCCESS)
		fprintf(stderr, "a tile did not restart\n");	/* wait_tiles() says which */
	if (wait_tiles(&rf, 1000))
		return 1;
	if (mts && (sync_tiles(&rf, XRFDC_DAC_TILE, -1) ||
		    sync_tiles(&rf, XRFDC_ADC_TILE, argc > 2 ? atoi(argv[2]) : -1)))
		return 1;
	return 0;
}
