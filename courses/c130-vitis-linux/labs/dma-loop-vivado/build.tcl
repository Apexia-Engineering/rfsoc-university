# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 modules 4 and 5: an AXI DMA whose output goes straight back to its input, and the processor's
# timers switched on. No converter and no outside clock are needed, so software can be tried on it
# before the clock chips are programmed. Run it with `make test`.
#
#   DDR <- HP0 <- SmartConnect <-+- DMA, memory to stream -> FIFO, 64 KB -+
#                                +- DMA, stream to memory <---------------+
set here [file dirname [file normalize [info script]]]
source $here/../../../c120-vivado-rtl/labs/tcl/c120.tcl
foreach {name v} {axi_dma 7.1 axis_data_fifo 2.0 xlconcat 2.1} { dict set c120::version $name $v }

c120::project dma_loop
create_bd_design dma_loop

# UART1, DDR and clocks come from the board's preset. The preset leaves the timers off.
c120::ps ps PSU__USE__M_AXI_GP0 1 PSU__USE__M_AXI_GP1 0 \
  PSU__USE__S_AXI_GP2 1 PSU__SAXIGP2__DATA_WIDTH 128 \
  PSU__USE__IRQ0 1 PSU__TTC0__PERIPHERAL__ENABLE 1
c120::cell proc_sys_reset reset
c120::cell smartconnect ctrl CONFIG.NUM_SI 1 CONFIG.NUM_MI 1
c120::cell smartconnect mem  CONFIG.NUM_SI 2 CONFIG.NUM_MI 1

# The memory side is the one of the RF design of course 120: 128 bits, 64-bit addresses, no
# scatter-gather and no realignment. So the same driver settings apply to both.
c120::cell axi_dma dma CONFIG.c_include_sg 0 CONFIG.c_sg_length_width 26 CONFIG.c_addr_width 64 \
  CONFIG.c_include_mm2s 1 CONFIG.c_m_axi_mm2s_data_width 128 CONFIG.c_m_axis_mm2s_tdata_width 128 \
  CONFIG.c_mm2s_burst_size 256 \
  CONFIG.c_include_s2mm 1 CONFIG.c_m_axi_s2mm_data_width 128 CONFIG.c_s2mm_burst_size 256
c120::cell axis_data_fifo fifo CONFIG.TDATA_NUM_BYTES 16 CONFIG.FIFO_DEPTH 4096 CONFIG.HAS_TLAST 1 CONFIG.HAS_TKEEP 1
c120::cell xlconcat irqs CONFIG.NUM_PORTS 2

c120::wire ps/pl_clk0 ps/maxihpm0_fpd_aclk ps/saxihp0_fpd_aclk reset/slowest_sync_clk ctrl/aclk mem/aclk \
  dma/s_axi_lite_aclk dma/m_axi_mm2s_aclk dma/m_axi_s2mm_aclk fifo/s_axis_aclk
c120::wire ps/pl_resetn0 reset/ext_reset_in
c120::wire reset/peripheral_aresetn ctrl/aresetn mem/aresetn dma/axi_resetn fifo/s_axis_aresetn
c120::bus ps/M_AXI_HPM0_FPD ctrl/S00_AXI
c120::bus ctrl/M00_AXI      dma/S_AXI_LITE
c120::bus dma/M_AXI_MM2S    mem/S00_AXI
c120::bus dma/M_AXI_S2MM    mem/S01_AXI
c120::bus mem/M00_AXI       ps/S_AXI_HP0_FPD
c120::bus dma/M_AXIS_MM2S   fifo/S_AXIS
c120::bus fifo/M_AXIS       dma/S_AXIS_S2MM
c120::wire dma/mm2s_introut irqs/In0
c120::wire dma/s2mm_introut irqs/In1
c120::wire irqs/dout        ps/pl_ps_irq0

c120::address dma/S_AXI_LITE/Reg 0xA0040000 64K
foreach half {MM2S S2MM} {   ;# the DMA may reach all of the DDR, and nothing else
  assign_bd_address -target_address_space [get_bd_addr_spaces dma/Data_$half] [get_bd_addr_segs ps/SAXIGP2/HP0_DDR_*]
  exclude_bd_addr_seg -target_address_space [get_bd_addr_spaces dma/Data_$half] [get_bd_addr_segs ps/SAXIGP2/HP0_LPS_OCM]
}
c120::close_bd
if {[c120::setting STOP ""] eq "project"} { return }
c120::build dma_loop_wrapper dma_loop_i
