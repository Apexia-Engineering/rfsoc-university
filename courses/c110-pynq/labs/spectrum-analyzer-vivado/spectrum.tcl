# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 12: put the capstone core beside the capture path of module 9.
#
# `make project` runs it after capture.tcl, in the same folder. It needs build/core, which
# `make core` fills with the capstone's sources and the tables for its ROMs.
#
#   rfdc m22/m23 -> iq_join -+-> iq_packetizer -> FIFO -> DMA      module 9, unchanged
#                            +-> spectrum_core -> AXI4-Lite        this file

set here [file dirname [file normalize [info script]]]
set core [file normalize $here/build/core]
if {![file exists $core/hann4096.mem]} {
  puts "spectrum: FAIL, $core has no tables. Run `make core` first"
  exit 1
}

open_project ./base/base.xpr
add_files -norecurse [glob $core/*.sv $core/*.v $core/*.mem]
update_compile_order -fileset sources_1
open_bd_design [get_files base.bd]

current_bd_instance [get_bd_cells radio/receiver/capture]
create_bd_cell -type module -reference spectrum_core spectrum_core

# Samples: the join's second copy, on the converter's clock. Nothing between them can lose a
# sample, so overflow_in is tied low.
connect_bd_intf_net [get_bd_intf_pins iq_join/m1_axis] [get_bd_intf_pins spectrum_core/s_axis]
connect_bd_net [get_bd_pins s_axis_aclk]    [get_bd_pins spectrum_core/aclk]
connect_bd_net [get_bd_pins s_axis_aresetn] [get_bd_pins spectrum_core/aresetn]
connect_bd_net [get_bd_pins no_irq/dout]    [get_bd_pins spectrum_core/overflow_in]

# Registers: one more port on the interconnect, which crosses from 100 MHz to the converter's clock.
set_property CONFIG.NUM_MI {3} [get_bd_cells axi_interconnect_hpm]
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_hpm/M02_AXI] [get_bd_intf_pins spectrum_core/s_axi]
connect_bd_net [get_bd_pins s_axis_aclk]    [get_bd_pins axi_interconnect_hpm/M02_ACLK]
connect_bd_net [get_bd_pins s_axis_aresetn] [get_bd_pins axi_interconnect_hpm/M02_ARESETN]
# spectrum_core/irq stays open: the driver polls STATUS. To use it, synchronize it to s_axi_aclk
# first, then take the place of no_irq on concat_irq/In1.
current_bd_instance /

# The last of the three address ranges that channel_21 left free. 64 KB holds the power window.
assign_bd_address -offset 0xB00B0000 -range 0x00010000 \
  -target_address_space [get_bd_addr_spaces zynq_ultra_ps_e_0/Data] \
  [get_bd_addr_segs radio/receiver/capture/spectrum_core/s_axi/reg0] -force

validate_bd_design
save_bd_design
close_project
