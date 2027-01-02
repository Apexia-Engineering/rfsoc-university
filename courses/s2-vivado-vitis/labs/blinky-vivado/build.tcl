# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Build the blinky with Vivado's non-project flow. Run it from a build folder:
#   vivado -mode batch -source ../build.tcl
#
# Settings, from the environment:
#   HDL     vhdl (default) or sv
#   BOARD   4x2 (default): pins, bitstream.  any: the core only, no bitstream
#   PART    the part. Default for 4x2: the chip on the board, a -2. Default for any: a small
#           MPSoC that Vivado's free tier covers.
#
# The script refuses to write a bitstream it does not trust. Each check below names a way a
# build can finish "successfully" and still be wrong.

proc setting {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}
proc say  {text} { puts "blinky: $text" }
proc fail {text} { puts "blinky: FAIL, $text"; exit 1 }

set here  [file dirname [file normalize [info script]]]
set rtl   [file normalize $here/../blinky/rtl]
set hdl   [setting HDL vhdl]
set board [setting BOARD 4x2]

if {$board eq "4x2"} {
  set top  blinky_4x2
  set part [setting PART xczu48dr-ffvg1517-2-e]
  set xdc  $here/blinky_4x2.xdc
  set names {blinky blinky_4x2}
} else {
  set top  blinky
  set part [setting PART xczu1cg-sbva484-1-e]
  set xdc  $here/blinky_any.xdc
  set names {blinky}
}

# ---------------------------------------------------------------- is the part installed?
if {[llength [get_parts -quiet $part]] == 0} {
  fail "this Vivado does not know $part. Is its device family installed (module 3)?"
}

# ---------------------------------------------------------------- read, synthesize
foreach n $names {
  if {$hdl eq "vhdl"} { read_vhdl -vhdl2008 $rtl/$n.vhd } else { read_verilog -sv $rtl/$n.sv }
}
read_xdc $xdc
synth_design -top $top -part $part
report_utilization -file utilization_synth.txt

set regs [llength [all_registers]]
say "$top on $part, $regs registers after synthesis"
if {$regs == 0} { fail "synthesis removed every register, so nothing will blink" }

# ---------------------------------------------------------------- place, route, report
opt_design
place_design
route_design
report_utilization    -file utilization.txt
report_timing_summary -file timing.txt
report_drc            -file drc.txt
write_checkpoint -force $top.dcp

# ---------------------------------------------------------------- do not trust, check
set clocks [llength [get_clocks -quiet]]
if {$clocks == 0} { fail "no clock is defined, so timing was never checked. Did create_clock apply?" }
# A wrong period is worse than none: every number looks right. This design is written for 100 MHz.
set period [get_property PERIOD [lindex [get_clocks] 0]]
if {abs($period - 10.0) > 0.001} { fail "the clock period is $period ns, and this design needs 10 ns (100 MHz)" }

set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
set whs [get_property SLACK [get_timing_paths -hold  -max_paths 1 -nworst 1]]
say "$clocks clock(s) of $period ns, worst setup slack $wns ns, worst hold slack $whs ns"
# An unconstrained path has an infinite slack. Tcl counts "inf" as a number, so test for digits.
foreach slack [list $wns $whs] {
  if {![regexp {^-?[0-9]+(\.[0-9]+)?$} $slack]} { fail "the worst slack is '$slack', so that path is not constrained" }
}
if {$wns < 0 || $whs < 0} { fail "timing is not met (see timing.txt)" }

set critical [get_msg_config -severity {CRITICAL WARNING} -count]
say "$critical critical warning(s)"
if {$critical > 0} { fail "read every critical warning in vivado.log before you use this build" }

if {$board ne "4x2"} { say "PASS, no bitstream for a part with no board"; exit 0 }

# ---------------------------------------------------------------- stamp it, write it
# USERID is a 32-bit number stored in the bitstream. Vivado can read it back from the chip, so
# program.tcl can prove that the chip holds this build and not yesterday's. The git commit names
# the build only if nothing was edited since. With uncommitted edits, or no git, use the time.
if {[catch {exec git -C $here status --porcelain --untracked-files=no -- $here $here/../blinky} edits] || $edits ne ""
    || [catch {exec git -C $here rev-parse --short=8 HEAD} stamp]} {
  set stamp [format %08x [clock seconds]]
  say "uncommitted changes or no git, so this build is named after the time"
}
set stamp [string range $stamp 0 7]
set_property BITSTREAM.CONFIG.USERID 0x$stamp [current_design]
write_bitstream -force $top.bit

set f [open $top.userid w]; puts $f $stamp; close $f
say "$top.bit is [file size $top.bit] bytes, USERID $stamp"
say "PASS"
exit 0
