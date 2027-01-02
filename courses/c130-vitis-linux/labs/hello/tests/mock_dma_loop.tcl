# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Teaches the pretend Vivado of course 120 the three blocks that the DMA loopback design adds, with
# their pins as in AMD PG021 and PG085, and then runs the design's build script.
set ::ip(axi_dma) {s_axi_lite_aclk c m_axi_mm2s_aclk c m_axi_s2mm_aclk c axi_resetn r mm2s_introut o s2mm_introut o
  S_AXI_LITE s M_AXI_MM2S m M_AXI_S2MM m M_AXIS_MM2S m S_AXIS_S2MM s}
set ::ip(axis_data_fifo) {s_axis_aclk c s_axis_aresetn r S_AXIS s M_AXIS m}
set ::ip(xlconcat) {In0 i In1 i dout o}
lappend ::ip(zynq_ultra_ps_e) saxihp0_fpd_aclk c pl_ps_irq0 i S_AXI_HP0_FPD s
lappend ::ip(smartconnect) S01_AXI s

rename get_bd_addr_segs mock_segs
proc get_bd_addr_segs {n} {   ;# the PS memory as a slave, and the DMA's register port, which has its own name
  if {$n in {ps/SAXIGP2/HP0_DDR_* ps/SAXIGP2/HP0_LPS_OCM dma/S_AXI_LITE/Reg}} { return $n }
  return [mock_segs $n]
}
rename assign_bd_address mock_assign
set ::reach {}
proc assign_bd_address {args} {
  if {"-offset" in $args} { return [mock_assign {*}$args] }
  lappend ::reach [dict get [lrange $args 0 1] -target_address_space]
}
proc exclude_bd_addr_seg {args} {}

source [file dirname [file normalize [info script]]]/../../dma-loop-vivado/build.tcl
if {$::reach ne {dma/Data_MM2S dma/Data_S2MM}} { error "a DMA channel cannot reach the memory: $::reach" }
foreach p {dma/M_AXI_MM2S dma/M_AXI_S2MM dma/M_AXIS_MM2S dma/S_AXIS_S2MM ps/S_AXI_HP0_FPD} {
  if {![info exists ::inet($p)]} { error "$p is open" }
}
