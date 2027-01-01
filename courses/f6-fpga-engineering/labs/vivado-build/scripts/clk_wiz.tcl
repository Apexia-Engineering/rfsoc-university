# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 modules 5 and 6: make a clocking wizard from Tcl, then read back what it chose.
#   make clkwiz                         200 MHz in, 307.2 MHz out
#   make clkwiz FIN=122.880 FOUT=307.2  another pair, in MHz

set part [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu1cg-sbva484-1-e"}]
set fin  [expr {[info exists ::env(FIN)]  ? $::env(FIN)  : "200.000"}]
set fout [expr {[info exists ::env(FOUT)] ? $::env(FOUT) : "307.200"}]

create_project -in_memory -part $part
# Ask the catalog for the core by name, so the script survives a new core version.
create_ip -vlnv [get_property VLNV [lindex [get_ipdefs -filter {NAME == clk_wiz}] 0]] \
  -module_name clk_fabric -dir . -force
set_property -dict [list \
  CONFIG.PRIM_IN_FREQ $fin \
  CONFIG.CLKOUT1_REQUESTED_OUT_FREQ $fout \
  CONFIG.USE_LOCKED true \
  CONFIG.RESET_TYPE ACTIVE_LOW \
] [get_ips clk_fabric]
generate_target {instantiation_template synthesis simulation} [get_ips clk_fabric]

# What you asked for is a request. These lines are what you got.
set ip [get_ips clk_fabric]
set m [get_property CONFIG.MMCM_CLKFBOUT_MULT_F $ip]
set d [get_property CONFIG.MMCM_DIVCLK_DIVIDE $ip]
set o [get_property CONFIG.MMCM_CLKOUT0_DIVIDE_F $ip]
puts "M $m, D $d, O $o"
puts "VCO     [expr {$fin * $m / $d}] MHz"
puts "output  [expr {$fin * $m / $d / $o}] MHz, asked for $fout MHz"
puts "jitter  [get_property CONFIG.CLKOUT1_JITTER $ip] ps, phase error [get_property CONFIG.CLKOUT1_PHASE_ERROR $ip] ps"
