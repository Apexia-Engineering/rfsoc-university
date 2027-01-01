/*
 * SPDX-FileCopyrightText: 2018-2022 Xilinx, Inc.
 * SPDX-FileCopyrightText: 2022-2026 Advanced Micro Devices, Inc.
 * SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * A stand-in for AMD's xrfdc.h, just big enough to compile amd/xrfdc_mts.c on a laptop.
 *
 * The register offsets, masks, status codes and structures below are AMD's, copied from xrfdc.h and
 * xrfdc_hw.h in embeddedsw (MIT license). What changes is the bottom of the file: register reads and
 * writes go to a simulated converter (sim/converter.c) instead of an AXI bus.
 */
#ifndef RFDC_H_
#define RFDC_H_

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;

/* ---- constants from xrfdc.h and xrfdc_hw.h ---- */
#define XRFDC_DAC_TILE_CTRL_STATS_ADDR(X) (0x4000U + (X * 0x4000U))
#define XRFDC_ADC_TILE_CTRL_STATS_ADDR(X) (0x14000U + (X * 0x4000U))
#define XRFDC_ADC_FABRIC_ISR_OFFSET 0x010U
#define XRFDC_ADC_TILE 0U
#define XRFDC_ADC_TILE_DRP_ADDR(X) (0x16000U + (X * 0x4000U))
#define XRFDC_BLK_ID0 0x0U
#define XRFDC_BLK_ID4 0x4U
#define XRFDC_BLOCK_ADDR_OFFSET(X) (X * 0x400U)
#define XRFDC_BLOCK_BASE(Type, Tile, Block) \
	((Type) == XRFDC_ADC_TILE ? (XRFDC_ADC_TILE_DRP_ADDR(Tile) + XRFDC_BLOCK_ADDR_OFFSET(Block)) : \
				    (XRFDC_DAC_TILE_DRP_ADDR(Tile) + XRFDC_BLOCK_ADDR_OFFSET(Block)))
#define XRFDC_CG_CYCLES_KEPT_X16 1U
#define XRFDC_CG_CYCLES_KEPT_X20 2U
#define XRFDC_CG_CYCLES_KEPT_X24 1U
#define XRFDC_CG_CYCLES_KEPT_X3_X6_X12 2U
#define XRFDC_CG_CYCLES_KEPT_X40 1U
#define XRFDC_CG_CYCLES_KEPT_X5_X10 4U
#define XRFDC_CG_CYCLES_TOTAL_X16 2U
#define XRFDC_CG_CYCLES_TOTAL_X20 5U
#define XRFDC_CG_CYCLES_TOTAL_X24 3U
#define XRFDC_CG_CYCLES_TOTAL_X3_X6_X12 3U
#define XRFDC_CG_CYCLES_TOTAL_X40 5U
#define XRFDC_CG_CYCLES_TOTAL_X5_X10 5U
#define XRFDC_CG_FIXED_OFS 2U
#define XRFDC_CLK_NETWORK_CTRL1 0x90U
#define XRFDC_COMPONENT_IS_READY 0x11111111U
#define XRFDC_CTRL_STS_BASE(Type, Tile) \
	((Type) == XRFDC_ADC_TILE ? XRFDC_ADC_TILE_CTRL_STATS_ADDR(Tile) : XRFDC_DAC_TILE_CTRL_STATS_ADDR(Tile))
#define XRFDC_DAC_FABRIC_ISR_OFFSET 0x014U
#define XRFDC_DAC_INTERP_CTRL_OFFSET 0x040U
#define XRFDC_DAC_TILE 1U
#define XRFDC_DAC_TILE_DRP_ADDR(X) (0x6000U + (X * 0x4000U))
#define XRFDC_DATAPATH_MODE_DUC_0_FSDIVFOUR 2U
#define XRFDC_DATAPATH_MODE_FSDIVFOUR_FSDIVTWO 3U
#define XRFDC_DISABLED 0
#define XRFDC_DIST_CTRL_DIST_SRC_PLL 0x800U
#define XRFDC_DRP_BASE(type, tile) \
	((type) == XRFDC_ADC_TILE ? XRFDC_ADC_TILE_DRP_ADDR(tile) : XRFDC_DAC_TILE_DRP_ADDR(tile))
#define XRFDC_ENABLED 1
#define XRFDC_GEN3 2
#define XRFDC_HSCOM_ADDR 0x1C00U
#define XRFDC_HSCOM_CLK_DSTR_OFFSET 0x088U
#define XRFDC_INTERP_DECIM_10X 0xAU
#define XRFDC_INTERP_DECIM_12X 0xCU
#define XRFDC_INTERP_DECIM_16X 0x10U
#define XRFDC_INTERP_DECIM_1X 0x1U
#define XRFDC_INTERP_DECIM_20X 0x14U
#define XRFDC_INTERP_DECIM_24X 0x18U
#define XRFDC_INTERP_DECIM_2X 0x2U
#define XRFDC_INTERP_DECIM_3X 0x3U
#define XRFDC_INTERP_DECIM_40X 0x28U
#define XRFDC_INTERP_DECIM_4X 0x4U
#define XRFDC_INTERP_DECIM_5X 0x5U
#define XRFDC_INTERP_DECIM_6X 0x6U
#define XRFDC_INTERP_DECIM_8X 0x8U
#define XRFDC_INTERP_MODE_I_MASK_EXT 0x0000003FU
#define XRFDC_IP_BASE 0x0U
#define XRFDC_IXR_FIFOUSRDAT_MASK 0x0000000FU
#define XRFDC_MIXER_MODE_C2R 0x2U
#define XRFDC_MTS_ADC_MARKER 0x0018U
#define XRFDC_MTS_ADC_MARKER_CNT 0x0010U
#define XRFDC_MTS_AMARK_CNT_M 0x00FFU
#define XRFDC_MTS_AMARK_DONE_M 0x100000U
#define XRFDC_MTS_AMARK_LOC_M 0x0F0000U
#define XRFDC_MTS_BAD_REF_TILE 8192U
#define XRFDC_MTS_CLKSTAT (0x24U << 2U)
#define XRFDC_MTS_DAC_FABRIC_OFFSET 0x0C
#define XRFDC_MTS_DAC_FIFO_MARKER_CTRL (0x94U << 2U)
#define XRFDC_MTS_DAC_MARKER_CNT (0x92U << 2U)
#define XRFDC_MTS_DAC_MARKER_CTRL 0x0048U
#define XRFDC_MTS_DAC_MARKER_LOC (0x93U << 2U)
#define XRFDC_MTS_DELAY_CTRL 0x0028U
#define XRFDC_MTS_DELAY_OVER 16U
#define XRFDC_MTS_DELAY_VAL_M 0x041FU
#define XRFDC_MTS_DTC_INVALID 128U
#define XRFDC_MTS_FIFO_CTRL_ADC 0x0010U
#define XRFDC_MTS_FIFO_CTRL_DAC 0x0014U
#define XRFDC_MTS_IP_NOT_READY 64U
#define XRFDC_MTS_MARKER_MISM 8U
#define XRFDC_MTS_MARKER_RUN 4U
#define XRFDC_MTS_NOT_ENABLED 512U
#define XRFDC_MTS_NOT_SUPPORTED 1U
#define XRFDC_MTS_OK 0U
#define XRFDC_MTS_PLLEN_M 0x0001U
#define XRFDC_MTS_SCAN_INIT 0U
#define XRFDC_MTS_SCAN_RELOAD 1U
#define XRFDC_MTS_SRCAP_DIG (0x2CU << 2U)
#define XRFDC_MTS_SRCAP_DIG_M 0x0100U
#define XRFDC_MTS_SRCAP_EN_TRX_M 0x0400U
#define XRFDC_MTS_SRCAP_INIT_M 0x8200U
#define XRFDC_MTS_SRCAP_PLL (0x0CU << 2U)
#define XRFDC_MTS_SRCAP_PLL_M 0x0100U
#define XRFDC_MTS_SRCAP_T1 (0x24U << 2U)
#define XRFDC_MTS_SRCLR_PLL_M 0x0200U
#define XRFDC_MTS_SRCLR_T1_M 0x2000U
#define XRFDC_MTS_SRCOUNT_CTRL 0x004CU
#define XRFDC_MTS_SRCOUNT_M 0x00FFU
#define XRFDC_MTS_SRCOUNT_VAL 0x0050U
#define XRFDC_MTS_SRDIST 0x1CA0U
#define XRFDC_MTS_SRDTC_PLL (0x26U << 2U)
#define XRFDC_MTS_SRDTC_T1 (0x27U << 2U)
#define XRFDC_MTS_SRFLAG (0x49U << 2U)
#define XRFDC_MTS_SRFREQ_VAL 0x0054U
#define XRFDC_MTS_SYSREF_FREQ_NDONE 4096U
#define XRFDC_MTS_TARGET_LOW 32U
#define XRFDC_MTS_TIMEOUT 2U
#define XRFDC_NET_CTRL_CLK_T1_SRC_DIST 0x8U
#define XRFDC_NET_CTRL_CLK_T1_SRC_LOCAL 0x4U
#define XRFDC_NUM_OF_TILES2 0x2U
#define XRFDC_NUM_OF_TILES4 0x4U
#define XRFDC_SUCCESS 0U
#define XRFDC_TILE_DRP_OFFSET 0x2000U
#define XRFDC_TILE_ID0 0x0U
#define XRFDC_TILE_ID4 0x4U
#define XRFDC_TILE_ID_INV 0x4U
#define XRFDC_TILE_ID_MAX 0x3U

/* ---- structures from xrfdc.h ---- */
typedef struct {
	u32 IsEnabled;
	u32 TileState;
	u8 BlockStatusMask;
	u32 PowerUpState;
	u32 PLLState;
} XRFdc_TileStatus;

typedef struct {
	XRFdc_TileStatus DACTileStatus[4];
	XRFdc_TileStatus ADCTileStatus[4];
	u32 State;
} XRFdc_IPStatus;

typedef struct {
	double Freq;
	double PhaseOffset;
	u32 EventSource;
	u32 CoarseMixFreq;
	u32 MixerMode;
	u8 FineMixerScale;
	u8 MixerType;
} XRFdc_Mixer_Settings;

typedef struct {
	u32 RefTile;
	u32 IsPLL;
	int Target[4];
	int Scan_Mode;
	int DTC_Code[4];
	int Num_Windows[4];
	int Max_Gap[4];
	int Min_Gap[4];
	int Max_Overlap[4];
} XRFdc_MTS_DTC_Settings;

typedef struct {
	u32 RefTile;
	u32 Tiles;
	int Target_Latency;
	int Offset[4];
	int Latency[4];
	int Marker_Delay;
	int SysRef_Enable;
	XRFdc_MTS_DTC_Settings DTC_Set_PLL;
	XRFdc_MTS_DTC_Settings DTC_Set_T1;
} XRFdc_MultiConverter_Sync_Config;

typedef struct {
	u32 Count[4];
	u32 Loc[4];
} XRFdc_MTS_Marker;

typedef struct {
	u32 IPType;
	u32 MasterADCTile;
	u32 MasterDACTile;
	u32 ADCSysRefSource;
	u32 DACSysRefSource;
} XRFdc_Config;

typedef struct {
	XRFdc_Config RFdc_Config;
	u32 IsReady;
} XRFdc;

/* ---- ours from here on: the bus, the log and the questions the driver asks about the design ---- */
enum metal_log_level { METAL_LOG_ERROR = 3, METAL_LOG_WARNING = 4, METAL_LOG_INFO = 6, METAL_LOG_DEBUG = 7 };
void sim_log(int level, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
#define metal_log(level, ...) sim_log((int)(level), __VA_ARGS__)
#define Xil_AssertNonvoid(x) ((void)0)
#define Xil_AssertVoid(x) ((void)0)

u32 sim_read(u32 addr);
void sim_write(u32 addr, u32 data);
#define XRFdc_ReadReg(Inst, Base, Reg) ((void)(Inst), sim_read((u32)(Base) + (u32)(Reg)))
#define XRFdc_WriteReg(Inst, Base, Reg, Data) ((void)(Inst), sim_write((u32)(Base) + (u32)(Reg), (u32)(Data)))
#define XRFdc_ReadReg16(Inst, Base, Reg) ((u16)XRFdc_ReadReg(Inst, Base, Reg))
#define XRFdc_WriteReg16(Inst, Base, Reg, Data) XRFdc_WriteReg(Inst, Base, Reg, (u16)(Data))
#define XRFdc_RDReg(Inst, Base, Reg, Mask) ((u16)(XRFdc_ReadReg(Inst, Base, Reg) & (Mask)))
#define XRFdc_ClrSetReg(Inst, Base, Reg, Mask, Data) \
	XRFdc_WriteReg(Inst, Base, Reg, (sim_read((u32)(Base) + (u32)(Reg)) & ~(u32)(Mask)) | ((u32)(Data) & (Mask)))

u32 XRFdc_GetIPStatus(XRFdc *InstancePtr, XRFdc_IPStatus *IPStatusPtr);
u32 XRFdc_CheckTileEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id);
u32 XRFdc_CheckBlockEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id);
u32 XRFdc_IsFifoEnabled(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id);
u32 XRFdc_IsHighSpeedADC(XRFdc *InstancePtr, u32 Tile);
u32 XRFdc_GetDecimationFactor(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *Ptr);
u32 XRFdc_GetInterpolationFactor(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *Ptr);
u32 XRFdc_GetFabWrVldWords(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, u32 *Ptr);
u32 XRFdc_GetFabRdVldWords(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, u32 *Ptr);
u32 XRFdc_GetDataPathMode(XRFdc *InstancePtr, u32 Tile_Id, u32 Block_Id, u32 *ModePtr);
u32 XRFdc_GetMixerSettings(XRFdc *InstancePtr, u32 Type, u32 Tile_Id, u32 Block_Id, XRFdc_Mixer_Settings *Ptr);

u32 XRFdc_MultiConverter_Init(XRFdc_MultiConverter_Sync_Config *ConfigPtr, int *PLL_CodesPtr, int *T1_CodesPtr,
			      u32 RefTile);
u32 XRFdc_MultiConverter_Sync(XRFdc *InstancePtr, u32 Type, XRFdc_MultiConverter_Sync_Config *ConfigPtr);
u32 XRFdc_MTS_Sysref_Config(XRFdc *InstancePtr, XRFdc_MultiConverter_Sync_Config *DACSyncConfigPtr,
			    XRFdc_MultiConverter_Sync_Config *ADCSyncConfigPtr, u32 SysRefEnable);

#endif
