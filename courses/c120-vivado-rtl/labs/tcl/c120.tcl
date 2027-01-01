# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# What every Vivado project of 120 modules 1 to 5 does the same way. A lab's build.tcl sources this
# file, describes its own block design, and calls c120::build. Nothing here is specific to one lab.
#
#   source ../tcl/c120.tcl
#   c120::project my_lab                    an empty project for the RFSoC 4x2
#   c120::rtl ../my-lab/rtl {core top}      your HDL, in the language HDL names
#   c120::ps ps PSU__... value              the processing system, board preset applied
#   ...                                     the rest of the block design
#   c120::close_bd                          check it, save it, wrap it
#   c120::build top core                    synthesize, implement, write the files and numbers.json
#
# Settings, from the environment:
#   HDL     vhdl (default) or sv
#   PART    the part. Default: the one in Real Digital's board file and in every public 4x2 design
#   JOBS    how many runs at once (default 4)

namespace eval c120 {
  variable board realdigital.org:rfsoc4x2:part0:1.0
  # The IP versions in PYNQ's RFSoC 4x2 base design. A newer Vivado may ask you to upgrade one.
  variable version {
    zynq_ultra_ps_e 3.5  proc_sys_reset 5.0  smartconnect 1.0
    axi_gpio 2.0         axi_bram_ctrl 4.1   ila 6.2
  }
}

proc c120::setting {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}
proc c120::say  {text} { puts "c120: $text" }
proc c120::fail {text} { puts "c120: FAIL, $text"; exit 1 }

# ---------------------------------------------------------------- the project
proc c120::project {name} {
  variable board
  variable part
  variable project $name
  set part [setting PART xczu48dr-ffvg1517-2-e]
  if {[llength [get_parts -quiet $part]] == 0} {
    fail "this Vivado does not know $part. Is the device family installed, and does the license cover it?"
  }
  if {[llength [get_board_parts -quiet $board]] == 0} {
    fail "no board file $board. Copy it in first (S2, board files)."
  }
  create_project -force $name [pwd]/$name -part $part
  set_property board_part $board [current_project]
  # A board file names a part too, and setting the board sets that part.
  if {[get_property PART [current_project]] ne $part} {
    say "the board file says [get_property PART [current_project]], you asked for $part: using yours"
    set_property part $part [current_project]
  }
  set_property target_language [expr {[setting HDL vhdl] eq "vhdl" ? "VHDL" : "Verilog"}] [current_project]
}

proc c120::rtl {folder names} {
  set ext [expr {[setting HDL vhdl] eq "vhdl" ? "vhd" : "sv"}]
  foreach n $names {
    set f [file normalize $folder/$n.$ext]
    if {![file exists $f]} { fail "no such file: $f" }
    add_files -norecurse $f
    if {$ext eq "vhd"} { set_property file_type {VHDL 2008} [get_files $f] }
  }
}

proc c120::xdc {file} { add_files -fileset constrs_1 -norecurse [file normalize $file] }

# ---------------------------------------------------------------- the block design
proc c120::cell {type name args} {
  variable version
  set c [create_bd_cell -type ip -vlnv xilinx.com:ip:$type:[dict get $version $type] $name]
  if {[llength $args]} { set_property -dict $args $c }
  return $c
}

# The processing system with the board's preset: MIO, DDR, reference clock. Extra arguments are
# parameter and value pairs without the CONFIG. in front.
proc c120::ps {name args} {
  set ps [cell zynq_ultra_ps_e $name]
  apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
  set ddr [get_property CONFIG.PSU__DDRC__BUS_WIDTH $ps]
  if {$ddr ne "64 Bit" || [get_property CONFIG.PSU__DDRC__SPEED_BIN $ps] ne "DDR4_2400R"} {
    fail "the board preset did not apply: the DDR is '$ddr'. Is the project's board_part set?"
  }
  set changes {}
  foreach {key value} $args { lappend changes CONFIG.$key $value }
  if {[llength $changes]} { set_property -dict $changes $ps }
  return $ps
}

# One wire, any number of pins. A name with a slash is a pin of a cell, one without is a port.
proc c120::wire {args} {
  set ends {}
  foreach e $args {
    set o [expr {[string match */* $e] ? [get_bd_pins -quiet $e] : [get_bd_ports -quiet $e]}]
    if {$o eq ""} { fail "no such pin or port: $e" }
    lappend ends $o
  }
  connect_bd_net {*}$ends
}

proc c120::bus {from to} {
  foreach e [list $from $to] { if {[get_bd_intf_pins -quiet $e] eq ""} { fail "no such interface: $e" } }
  connect_bd_intf_net [get_bd_intf_pins $from] [get_bd_intf_pins $to]
}

proc c120::port {dir name {width 1} {type ""}} {
  set cmd [list create_bd_port -dir $dir]
  if {$type ne ""} { lappend cmd -type $type }
  if {$width > 1} { lappend cmd -from [expr {$width - 1}] -to 0 }
  {*}$cmd $name
}

# Give a slave its place in the processor's memory map, out loud, so that software can rely on it.
proc c120::address {segment offset range} {
  assign_bd_address -offset $offset -range $range -target_address_space [get_bd_addr_spaces ps/Data] \
    [get_bd_addr_segs $segment] -force
  say "address: $segment at $offset, $range"
}

proc c120::close_bd {} {
  validate_bd_design
  save_bd_design
  set bd [get_files [current_bd_design].bd]
  make_wrapper -files $bd -top -import
}

# ---------------------------------------------------------------- the build
proc c120::finished {run} {
  if {[get_property PROGRESS [get_runs $run]] ne "100%"} {
    fail "$run stopped: [get_property STATUS [get_runs $run]]. Read its runme.log from the first ERROR down."
  }
}

proc c120::build {top core} {
  variable project
  set_property top $top [current_fileset]
  update_compile_order -fileset sources_1
  launch_runs synth_1 -jobs [setting JOBS 4]
  wait_on_run synth_1
  finished synth_1
  launch_runs impl_1 -to_step write_bitstream -jobs [setting JOBS 4]
  wait_on_run impl_1
  finished impl_1

  open_run impl_1
  report_timing_summary -file timing.txt
  report_utilization    -file utilization.txt
  numbers $top $core

  set runs $project/$project.runs/impl_1
  file copy -force $runs/$top.bit $top.bit
  if {[file exists $runs/$top.ltx]} { file copy -force $runs/$top.ltx $top.ltx }
  # PYNQ reads the address map and the clocks from the .hwh, and wants it beside the .bit.
  set hwh [glob -nocomplain $project/$project.gen/sources_1/bd/*/hw_handoff/*.hwh]
  if {[llength $hwh] != 1} { fail "expected one .hwh file, found [llength $hwh]" }
  file copy -force [lindex $hwh 0] $top.hwh
  write_hw_platform -fixed -force -include_bit -file $top.xsa
  say "wrote $top.bit, $top.hwh, $top.xsa, timing.txt, utilization.txt and numbers.json"
  say "a finished build is not a good build: now run gate.py on numbers.json"
}

# ---------------------------------------------------------------- the numbers a reviewer asks for
proc c120::count {text pattern} {
  return [expr {[regexp $pattern $text -> n] ? $n : "null"}]
}
proc c120::number {x} {
  # "inf" counts as a number in Tcl, so look for digits instead.
  return [expr {[regexp {^-?[0-9]+(\.[0-9]+)?$} $x] ? $x : "null"}]
}
proc c120::slack {kind} {
  set p [get_timing_paths -quiet -$kind -max_paths 1 -nworst 1]
  return [number [expr {$p eq "" ? "" : [get_property SLACK $p]}]]
}
proc c120::cells {filter} { return [llength [get_cells -quiet -hierarchical -filter $filter]] }

proc c120::numbers {top core} {
  variable part
  variable project
  set check [check_timing -return_string]
  set clocks {}
  foreach c [get_clocks -quiet] { lappend clocks "\"$c\": [number [get_property PERIOD $c]]" }
  # The runs are separate processes, so their messages are in their own logs.
  set critical 0
  foreach log [glob -nocomplain $project/$project.runs/*/runme.log] {
    set f [open $log]; incr critical [regexp -all -line {^CRITICAL WARNING: } [read $f]]; close $f
  }
  set mine "NAME =~ $core/* && REF_NAME =~"
  set f [open numbers.json w]
  puts $f "{"
  puts $f "  \"top\": \"$top\","
  puts $f "  \"part\": \"[get_property PART [current_project]]\","
  puts $f "  \"clocks\": {[join $clocks {, }]},"
  puts $f "  \"wns\": [slack setup],"
  puts $f "  \"whs\": [slack hold],"
  puts $f "  \"no_clock\": [count $check {no_clock \((\d+)\)}],"
  puts $f "  \"unconstrained\": [count $check {unconstrained_internal_endpoints \((\d+)\)}],"
  puts $f "  \"critical_warnings\": $critical,"
  puts $f "  \"registers\": [cells {REF_NAME =~ FD*E}],"
  puts $f "  \"core_registers\": [cells "$mine FD*E"],"
  puts $f "  \"core_luts\": [cells "$mine LUT?"],"
  puts $f "  \"core_bram36\": [expr {[cells "$mine RAMB36E2"] + 0.5 * [cells "$mine RAMB18E2"]}]"
  puts $f "}"
  close $f
}
