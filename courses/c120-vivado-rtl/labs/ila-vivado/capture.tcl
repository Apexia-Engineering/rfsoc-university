# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Arm the ILA, wait for the worker to run, save what it saw.
#   vivado_lab -mode batch -source capture.tcl -tclargs build/bram_share_top.ltx capture.csv
#
# Load the design from PYNQ first. Loading it there also starts pl_clk0, and without that clock
# there is no ILA to find. This script does not touch the bitstream.
#
# Settings, from the environment:
#   HW_SERVER   host:port of the hw_server (default localhost:3121, started for you)
#   DEVICE      the device to look for (default xczu48dr)
#   WAIT_MIN    minutes to wait for the trigger (default 2)

proc setting {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}
proc say  {text} { puts "capture: $text" }
proc fail {text} { puts "capture: FAIL, $text"; exit 1 }

lassign $argv ltx csv
if {![file exists $ltx]} { fail "no probes file at '$ltx'" }

open_hw_manager
connect_hw_server -url [setting HW_SERVER localhost:3121]
open_hw_target [lindex [get_hw_targets] 0]
set device [lindex [get_hw_devices -quiet [setting DEVICE xczu48dr]*] 0]
if {$device eq ""} { fail "no [setting DEVICE xczu48dr] in the chain" }
current_hw_device $device
set_property PROBES.FILE      $ltx $device
set_property FULL_PROBES.FILE $ltx $device
refresh_hw_device $device

set ila [lindex [get_hw_ilas -quiet -of_objects $device] 0]
if {$ila eq ""} { fail "no ILA found. Is the design loaded, and is pl_clk0 running?" }
set busy [get_hw_probes -quiet *busy* -of_objects $ila]
if {[llength $busy] != 1} { fail "expected one probe named busy, found [llength $busy]. Is the .ltx from this build?" }

# Trigger when busy goes from 0 to 1, and keep 16 samples from before that.
set_property CONTROL.TRIGGER_POSITION 16 $ila
set_property TRIGGER_COMPARE_VALUE eq1'bR $busy
run_hw_ila $ila
# --loaded matters: loading the design again would wipe the armed ILA.
say "armed. Now start the worker: python3 bram_share.py --loaded (on the board, as root)"
if {[catch {wait_on_hw_ila -timeout [setting WAIT_MIN 2] $ila} why]} { fail "no trigger: $why" }
# The manual does not say whether a timeout is an error, so ask. All unfinished states have "trigger" in the name.
set state [get_property STATUS.CORE_STATUS $ila]
if {[regexp -nocase trigger $state]} { fail "no trigger in time, the ILA is in state $state" }

write_hw_ila_data -force -csv_file $csv [upload_hw_ila_data $ila]
say "wrote $csv"
exit 0
