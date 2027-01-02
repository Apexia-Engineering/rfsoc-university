# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Load a bitstream into the RFSoC 4x2 over JTAG, and check that it really got there.
#   vivado     -mode batch -source program.tcl -tclargs build/blinky_4x2.bit
#   vivado_lab -mode batch -source program.tcl -tclargs build/blinky_4x2.bit     (no license)
#
# Settings, from the environment:
#   HW_SERVER   host:port of the hw_server (default localhost:3121, started for you)
#   HW_TARGET   part of a cable's name, when more than one cable is connected
#   DEVICE      the device to look for (default xczu48dr)
#   JTAG_HZ     TCK frequency, for a cable that is too long for the default

proc setting {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}
proc say  {text} { puts "program: $text" }
proc fail {text} { puts "program: FAIL, $text"; exit 1 }

set bit [lindex $argv 0]
if {$bit eq "" || ![file exists $bit]} { fail "no bitstream at '$bit'" }
set want [setting DEVICE xczu48dr]
say "$bit, [file size $bit] bytes"

open_hw_manager
connect_hw_server -url [setting HW_SERVER localhost:3121]

# ---------------------------------------------------------------- which cable?
set targets [get_hw_targets -quiet *[setting HW_TARGET ""]*]
if {[llength $targets] == 0} {
  fail "the hardware server sees no cable. Power, USB cable, udev rules (module 6)."
}
if {[llength $targets] > 1} {
  foreach t $targets { say "  $t" }
  fail "more than one cable. Name one with HW_TARGET."
}
current_hw_target [lindex $targets 0]
if {[setting JTAG_HZ ""] ne ""} { set_property PARAM.FREQUENCY [setting JTAG_HZ ""] [current_hw_target] }
open_hw_target

# ---------------------------------------------------------------- which chip?
set device ""
foreach d [get_hw_devices] {
  say "in the chain: $d, part [get_property PART $d]"
  if {[string match -nocase ${want}* [get_property PART $d]]} { set device $d }
}
if {$device eq ""} { fail "no $want in the chain. Is this the right board, and is it on?" }
current_hw_device $device

# ---------------------------------------------------------------- program, then ask the chip
set_property PROGRAM.FILE $bit $device
program_hw_devices $device
refresh_hw_device -quiet $device

set done [get_property -quiet REGISTER.IR.BIT5_DONE $device]
say "DONE reads $done"
if {$done ne "1"} { fail "the chip did not finish configuring" }

set id_file [file rootname $bit].userid
if {[file exists $id_file]} {
  set f [open $id_file]; set expected [string trim [read $f]]; close $f
  set actual [get_property -quiet REGISTER.USERCODE $device]
  say "USERCODE reads $actual, this build is $expected"
  if {![string match -nocase *$expected* $actual]} { fail "the chip holds some other bitstream" }
}
say "PASS, now look at the LEDs"
exit 0
