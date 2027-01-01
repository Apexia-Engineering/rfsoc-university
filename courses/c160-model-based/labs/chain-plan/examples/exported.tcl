# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The same settings with three mistakes of the kind a graphical tool makes easy to miss.
set_property -dict [list \
  CONFIG.ADC2_Sampling_Rate {4.9152} \
  CONFIG.ADC2_Refclk_Freq {491.520} \
  CONFIG.ADC2_PLL_Enable {true} \
  CONFIG.ADC2_Outclk_Freq {307.200} \
  CONFIG.ADC_Slice20_Enable {true} \
  CONFIG.ADC_Data_Type22 {1} \
  CONFIG.ADC_Mixer_Type22 {2} \
  CONFIG.ADC_Mixer_Mode22 {0} \
  CONFIG.ADC_NCO_Freq22 {1.2288} \
  CONFIG.ADC_Decimation_Mode22 {8} \
  CONFIG.ADC_Data_Width22 {2} \
] [get_bd_cells rfdc]
