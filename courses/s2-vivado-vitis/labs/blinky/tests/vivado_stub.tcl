# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# A pretend Vivado, just big enough to run build.tcl and program.tcl in tclsh. Every command
# answers from an environment variable, so a test can pretend that a build went wrong.
#   tclsh vivado_stub.tcl path/to/script.tcl [arguments]
# It proves the scripts parse, call commands in order and stop when they should. It cannot
# prove that Vivado agrees.

proc ask {name default} {
  if {[info exists ::env($name)]} { return $::env($name) }
  return $default
}
proc log {args} { puts "stub: $args" }

foreach c {read_vhdl read_verilog read_xdc synth_design opt_design place_design route_design \
           report_utilization report_timing_summary report_drc write_checkpoint set_property \
           open_hw_manager connect_hw_server open_hw_target current_hw_target \
           current_hw_device program_hw_devices refresh_hw_device} {
  proc $c {args} "log $c {*}\$args"
}
proc get_parts     {args} { return [ask STUB_PARTS [lindex $args end]] }
proc all_registers {args} { return [lrepeat [ask STUB_REGS 29] reg] }
proc get_clocks    {args} { return [ask STUB_CLOCKS sys_clk] }
proc get_timing_paths {args} { return [lindex $args 0] }
proc get_msg_config {args} { return [ask STUB_CRITICAL 0] }
proc current_design {} { return design }
proc write_bitstream {args} {
  log write_bitstream {*}$args
  set f [open [lindex $args end] w]; puts -nonewline $f [string repeat x 1000]; close $f
}
proc get_hw_targets {args} { return [ask STUB_TARGETS localhost:3121/xilinx_tcf/Example/1234] }
proc get_hw_devices {args} { return [ask STUB_DEVICES {xczu48dr_0 arm_dap_1}] }
proc get_property {args} {
  set args [lsearch -all -inline -not -exact $args -quiet]
  lassign $args name object
  switch -glob $name {
    SLACK               { if {$object eq "-setup"} { return [ask STUB_WNS 8.5] } else { return [ask STUB_WHS 0.05] } }
    PERIOD              { return [ask STUB_PERIOD 10.000] }
    PART                { return [regsub {_\d+$} $object {}] }
    REGISTER.IR.BIT5*   { return [ask STUB_DONE 1] }
    REGISTER.USERCODE   { return [ask STUB_USERCODE 0xffffffff] }
  }
}

set script [lindex $argv 0]
set argv   [lrange $argv 1 end]
source $script
