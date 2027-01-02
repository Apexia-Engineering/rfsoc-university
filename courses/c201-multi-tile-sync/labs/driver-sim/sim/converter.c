/*
 * SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * The registers AMD's multi-tile sync code touches, and nothing else. It holds no physics: Python
 * (mts_driver.py) decides what SYSREF flags and markers the tiles show, and this file serves them at
 * the addresses the driver reads. A Gen 3 part is assumed throughout.
 */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "xrfdc.h"

/* Filled in from Python. Index order: [0 = ADC, 1 = DAC][tile]. Keep in step with class Sim. */
typedef struct {
	u32 pl_sysref_alive;
	u32 sysref_words; /* SYSREF period, in AXI4-Stream clocks */
	u32 freq_done;
	u32 decim, interp, rd_words, wr_words, mixer_mode, datapath_mode;
	u32 tile_state[2][4];
	u32 mts_enabled[2][4];
	u32 block0[2][4];
	u32 scan_pll[2][4]; /* 1: this tile's own PLL is in use, so its PLL capture is scanned too */
	u32 count[2][4][4]; /* marker count and lane, per tile and FIFO */
	u32 loc[2][4][4];
	u32 done[2][4];
	u8 flags[2][2][4][128]; /* [type][0 = T1, 1 = PLL][tile][code] */
	/* results */
	u32 delay[2][4][4]; /* the delay register of every FIFO */
	u32 sysref_capture[2][4]; /* analog SYSREF capture left on or off */
} Sim;

static Sim S;
static u32 reg[2][4][0x4000 / 4];
static u32 polls;
static char text[1 << 20];
static size_t used;
static int log_level = METAL_LOG_INFO;
static XRFdc inst = { .RFdc_Config = { .IPType = XRFDC_GEN3 }, .IsReady = XRFDC_COMPONENT_IS_READY };

Sim *sim_state(void)
{
	return &S;
}

u32 sim_size(void)
{
	return (u32)sizeof(Sim);
}

const char *sim_text(void)
{
	return text;
}

void sim_reset(int level)
{
	memset(reg, 0, sizeof(reg));
	memset(text, 0, sizeof(text));
	used = 0;
	polls = 0;
	log_level = level;
}

void sim_log(int level, const char *fmt, ...)
{
	const char *name = level <= METAL_LOG_ERROR ? "error:     " : level == METAL_LOG_INFO ? "info:      " : "debug:     ";
	va_list ap;

	if (level > log_level || used > sizeof(text) - 2048)
		return;
	/* The prefix PYNQ's log handler prints (libmetal_stubs.c in its xrfdc package). */
	used += (size_t)snprintf(text + used, sizeof(text) - used, "metal: %s", name);
	va_start(ap, fmt);
	used += (size_t)vsnprintf(text + used, sizeof(text) - used, fmt, ap);
	va_end(ap);
}

/* Tiles start at 0x4000, one every 0x4000: DAC 0 to 3, then ADC 0 to 3. The first half of each is
 * control and status, the second half the converter's own registers. */
static int decode(u32 addr, u32 *type, u32 *tile, u32 *offs)
{
	if (addr < 0x4000U || addr >= 0x24000U)
		return 0;
	*tile = (addr - 0x4000U) / 0x4000U;
	*type = *tile < 4U ? XRFDC_DAC_TILE : XRFDC_ADC_TILE;
	*tile &= 3U;
	*offs = (addr - 0x4000U) % 0x4000U;
	return 1;
}

u32 sim_read(u32 addr)
{
	u32 type, tile, offs, drp, block;

	if (addr == XRFDC_MTS_SRCOUNT_VAL) {
		if (!S.pl_sysref_alive)
			return 0U;
		polls++;
		return polls > 200U ? 0xC8C8U : (polls << 8U) | polls;
	}
	if (addr == XRFDC_MTS_SRFREQ_VAL) {
		u32 half = (S.sysref_words << 1U) | (S.freq_done & 1U);
		return (half << 16U) | half;
	}
	if (!decode(addr, &type, &tile, &offs))
		return 0U;
	if (offs < 0x2000U) {
		if (offs == 0x28U && reg[type][tile][offs / 4U] == 0U)
			return S.mts_enabled[type][tile]; /* non-zero when the IP was built for MTS */
		if (type == XRFDC_ADC_TILE && offs >= XRFDC_MTS_ADC_MARKER_CNT && offs < XRFDC_MTS_ADC_MARKER_CNT + 16U) {
			u32 f = (offs - XRFDC_MTS_ADC_MARKER_CNT) / 4U;
			return (S.count[type][tile][f] & 0xFFU) | ((S.loc[type][tile][f] & 0xFU) << 16U) | (S.done[type][tile] << 20U);
		}
		return reg[type][tile][offs / 4U];
	}
	drp = offs - 0x2000U;
	if (drp >= XRFDC_HSCOM_ADDR) {
		u32 r = drp - XRFDC_HSCOM_ADDR;
		if (r == XRFDC_MTS_SRFLAG) {
			u32 t1 = reg[type][tile][(offs - r + XRFDC_MTS_SRDTC_T1) / 4U] & 127U;
			u32 pll = reg[type][tile][(offs - r + XRFDC_MTS_SRDTC_PLL) / 4U] & 127U;
			return ((u32)S.flags[type][0][tile][t1] << 4U) | ((u32)S.flags[type][1][tile][pll] << 2U);
		}
		if (r == XRFDC_CLK_NETWORK_CTRL1)
			return reg[type][tile][offs / 4U] | (S.scan_pll[type][tile] ? 0U : XRFDC_NET_CTRL_CLK_T1_SRC_DIST);
		return reg[type][tile][offs / 4U];
	}
	block = (drp / 0x400U) & 3U;
	if (type == XRFDC_DAC_TILE && drp % 0x400U == XRFDC_MTS_DAC_MARKER_CNT)
		return S.count[type][tile][block];
	if (type == XRFDC_DAC_TILE && drp % 0x400U == XRFDC_MTS_DAC_MARKER_LOC)
		return S.loc[type][tile][block];
	if (type == XRFDC_DAC_TILE && drp % 0x400U == XRFDC_DAC_INTERP_CTRL_OFFSET)
		return S.interp;
	return reg[type][tile][offs / 4U];
}

void sim_write(u32 addr, u32 data)
{
	u32 type, tile, offs, drp;

	if (addr == XRFDC_MTS_SRCOUNT_CTRL)
		polls = 0;
	if (!decode(addr, &type, &tile, &offs))
		return;
	reg[type][tile][offs / 4U] = data;
	if (offs < 0x2000U)
		return;
	drp = offs - 0x2000U;
	if (drp < XRFDC_HSCOM_ADDR && drp % 0x400U == XRFDC_MTS_DAC_FABRIC_OFFSET)
		S.delay[type][tile][(drp / 0x400U) & 3U] = data & 0x1FU;
	if (drp == XRFDC_HSCOM_ADDR + XRFDC_MTS_SRCAP_T1)
		S.sysref_capture[type][tile] = (data >> 14U) & 1U;
}

/* ---- the questions the driver asks about the design ---- */
u32 XRFdc_GetIPStatus(XRFdc *InstancePtr, XRFdc_IPStatus *IPStatusPtr)
{
	u32 t;

	(void)InstancePtr;
	for (t = 0U; t < 4U; t++) {
		IPStatusPtr->ADCTileStatus[t].TileState = S.tile_state[XRFDC_ADC_TILE][t];
		IPStatusPtr->DACTileStatus[t].TileState = S.tile_state[XRFDC_DAC_TILE][t];
	}
	return XRFDC_SUCCESS;
}

u32 XRFdc_CheckTileEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id)
{
	(void)InstancePtr;
	return S.tile_state[Type][Tile_Id] != 0U ? XRFDC_SUCCESS : 1U;
}

u32 XRFdc_CheckBlockEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id)
{
	(void)InstancePtr;
	return (Block_Id != 0U || S.block0[Type][Tile_Id] != 0U) ? XRFDC_SUCCESS : 1U;
}

u32 XRFdc_IsFifoEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id)
{
	(void)InstancePtr;
	(void)Type;
	(void)Tile_Id;
	return (Block_Id & 1U) == 0U; /* a dual tile, as on the ZCU208: FIFOs 0 and 2 */
}

u32 XRFdc_IsHighSpeedADC(XRFdc *InstancePtr, u32 Tile)
{
	(void)InstancePtr;
	(void)Tile;
	return 1U;
}

u32 XRFdc_GetDecimationFactor(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *Ptr)
{
	(void)InstancePtr;
	(void)Tile_Id;
	(void)Block_Id;
	*Ptr = S.decim;
	return XRFDC_SUCCESS;
}

u32 XRFdc_GetInterpolationFactor(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *Ptr)
{
	(void)InstancePtr;
	(void)Tile_Id;
	(void)Block_Id;
	*Ptr = S.interp;
	return XRFDC_SUCCESS;
}

u32 XRFdc_GetFabWrVldWords(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, u32 *Ptr)
{
	(void)InstancePtr;
	(void)Type;
	(void)Tile_Id;
	(void)Block_Id;
	*Ptr = S.wr_words;
	return XRFDC_SUCCESS;
}

u32 XRFdc_GetFabRdVldWords(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, u32 *Ptr)
{
	(void)InstancePtr;
	(void)Type;
	(void)Tile_Id;
	(void)Block_Id;
	*Ptr = S.rd_words;
	return XRFDC_SUCCESS;
}

u32 XRFdc_GetDataPathMode(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *ModePtr)
{
	(void)InstancePtr;
	(void)Tile_Id;
	(void)Block_Id;
	*ModePtr = S.datapath_mode;
	return XRFDC_SUCCESS;
}

u32 XRFdc_GetMixerSettings(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, XRFdc_Mixer_Settings *Ptr)
{
	(void)InstancePtr;
	(void)Type;
	(void)Tile_Id;
	(void)Block_Id;
	memset(Ptr, 0, sizeof(*Ptr));
	Ptr->MixerMode = S.mixer_mode;
	return XRFDC_SUCCESS;
}

/* ---- entry points for Python ---- */
u32 sim_init(XRFdc_MultiConverter_Sync_Config *cfg, int *pll, int *t1, u32 ref)
{
	return XRFdc_MultiConverter_Init(cfg, pll, t1, ref);
}

u32 sim_sync(u32 type, XRFdc_MultiConverter_Sync_Config *cfg)
{
	return XRFdc_MultiConverter_Sync(&inst, type, cfg);
}
