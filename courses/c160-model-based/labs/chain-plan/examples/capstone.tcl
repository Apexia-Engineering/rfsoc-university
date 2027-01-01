# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The converter settings the capstone needs, for ADC_A of the RFSoC 4x2: tile 226, block 1.
# Written by hand with the property names Vivado uses for the RF Data Converter IP. Not a
# complete IP configuration, and not run in Vivado.
set_property -dict [list \
  CONFIG.ADC2_Sampling_Rate {4.9152} \
  CONFIG.ADC2_Refclk_Freq {491.520} \
  CONFIG.ADC2_PLL_Enable {true} \
  CONFIG.ADC2_Outclk_Freq {307.200} \
  CONFIG.ADC_Slice22_Enable {true} \
  CONFIG.ADC_Data_Type22 {1} \
  CONFIG.ADC_Mixer_Type22 {2} \
  CONFIG.ADC_Mixer_Mode22 {0} \
  CONFIG.ADC_NCO_Freq22 {-1.2288} \
  CONFIG.ADC_Decimation_Mode22 {16} \
  CONFIG.ADC_Data_Width22 {1} \
] [get_bd_cells rfdc]
