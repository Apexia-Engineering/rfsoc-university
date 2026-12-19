# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 17: build uart_echo with Vivado's non-project flow.
# Synthesis, placement and routing run in memory; reports land in build/.
# There is no bitstream yet: that needs a board's pin assignments (the XDC
# shows where they go), and the Tier 0 board is chosen in F6.

set here  [file dirname [file normalize [info script]]]
set labs  [file dirname $here]
set part  [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu1cg-sbva484-1-e"}]
set rx    [expr {[info exists ::env(RX)] ? $::env(RX) : "solution"}]

read_vhdl -vhdl2008 [list \
  $labs/uart/rtl/uart_tx.vhd \
  $labs/uart/$rx/uart_rx.vhd \
  $labs/vunit/rtl/fifo_sync.vhd \
  $labs/uart/rtl/uart_echo.vhd \
]
read_xdc $here/uart_echo.xdc

# 100 MHz and 115200 baud: 868 clocks per bit.
synth_design -top uart_echo -part $part -generic CLKS_PER_BIT=868
report_utilization -file utilization_synth.txt

opt_design
place_design
route_design

report_utilization    -file utilization.txt
report_timing_summary -file timing.txt
report_drc            -file drc.txt

set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
set whs [get_property SLACK [get_timing_paths -hold -max_paths 1 -nworst 1]]
puts "uart-vivado: part $part, worst setup slack $wns ns, worst hold slack $whs ns"
if {$wns < 0 || $whs < 0} {
  puts "uart-vivado: FAIL, timing is not met (see build/timing.txt)"
  exit 1
}
puts "uart-vivado: PASS"
