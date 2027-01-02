# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# A pretend Vivado, good enough to dry-run the build scripts of 120 modules 1 to 5.
#
# It knows the pins of the IP blocks these labs use, as AMD's product guides list them, and it
# complains when a script names a pin that does not exist, drives a net twice, leaves a clock pin
# open or puts two slaves at one address. It builds nothing and knows nothing about timing.
#
# MOCK_* environment variables change what it reports, to see whether a script notices.

proc mock_env {n d} { if {[info exists ::env(MOCK_$n)]} { return $::env(MOCK_$n) }; return $d }
proc mock_err {t} { error "mock: $t" }
array set ::cell {}; array set ::pin {}; array set ::ipin {}; array set ::port {}; array set ::cfg {}
array set ::net {}; array set ::inet {}; array set ::prop {}; array set ::addr {}; set ::files {}; set ::nets 0

# dir kind: o output, i input, c clock input, r reset input
set ::ip(zynq_ultra_ps_e) {pl_clk0 o pl_clk1 o pl_resetn0 o maxihpm0_fpd_aclk c maxihpm1_fpd_aclk c M_AXI_HPM0_FPD m M_AXI_HPM1_FPD m}
set ::ip(proc_sys_reset)  {slowest_sync_clk c ext_reset_in r aux_reset_in i mb_debug_sys_rst i dcm_locked i peripheral_aresetn o peripheral_reset o interconnect_aresetn o bus_struct_reset o mb_reset o}
set ::ip(smartconnect)    {aclk c aresetn r S00_AXI s M00_AXI m M01_AXI m M02_AXI m}
set ::ip(axi_gpio)        {s_axi_aclk c s_axi_aresetn r S_AXI s gpio_io_i i gpio_io_o o gpio_io_t o gpio2_io_i i gpio2_io_o o gpio2_io_t o}
set ::ip(axi_bram_ctrl)   {s_axi_aclk c s_axi_aresetn r S_AXI s bram_rst_a o bram_clk_a o bram_en_a o bram_we_a o bram_addr_a o bram_wrdata_a o bram_rddata_a i}
set ::segment(axi_gpio) Reg; set ::segment(axi_bram_ctrl) Mem0

proc opts {argl flags} {   ;# split {-key value} pairs from the rest
  set o [dict create]; set rest {}
  for {set i 0} {$i < [llength $argl]} {incr i} {
    set a [lindex $argl $i]
    if {[string match -* $a] && ![string is double -strict $a]} {
      if {$a in $flags} { dict set o $a 1 } else { dict set o $a [lindex $argl [incr i]] }
    } else { lappend rest $a }
  }
  return [list $o $rest]
}

# ---------------------------------------------------------------- project
proc get_parts {args} { return [mock_env PARTS [lindex $args end]] }
proc get_board_parts {args} { return [mock_env BOARDS [lindex $args end]] }
proc create_project {args} { lassign [opts $args {-force}] o r; lassign $r ::project ::folder; set ::prop(project,PART) [dict get $o -part]; file mkdir $::folder }
proc current_project {} { return project }
proc current_fileset {} { return sources_1 }
proc add_files {args} {
  lassign [opts $args {-norecurse}] o r
  foreach f $r { if {![file exists $f]} { mock_err "no file $f" }; lappend ::files $f }
}
proc get_files {args} { return [lindex $args end] }
proc update_compile_order {args} {}
proc set_property {args} {
  if {[lindex $args 0] eq "-dict"} { lassign [lrange $args 1 2] d o } else { lassign $args k v o; set d [list $k $v] }
  foreach {k v} $d {
    set ::prop($o,[string toupper $k]) $v
    if {[string equal -nocase $k board_part]} { set ::prop(project,PART) [mock_env BOARDPART xczu48dr-ffvg1517-2-e] }
    if {[info exists ::cell($o)]} {
      if {![string match CONFIG.* $k]} { mock_err "$k on a cell needs CONFIG." }
      set ::cfg($o,$k) $v
    }
  }
}
proc get_property {k o} {
  set k [string toupper $k]
  if {$k eq "PERIOD"} { return [dict get [mock_clocks] $o] }
  if {[info exists ::prop($o,$k)]} { return $::prop($o,$k) }
  return ""
}

# ---------------------------------------------------------------- block design
proc create_bd_design {n} { set ::bd $n }
proc current_bd_design {} { return $::bd }
proc create_bd_cell {args} {
  lassign [opts $args {}] o name
  lassign [split [dict get $o -vlnv] :] vendor lib type ver
  if {![info exists ::ip($type)]} { mock_err "unknown IP $type" }
  set name [lindex $name 0]; set ::cell($name) $type
  foreach {p d} $::ip($type) { if {$d in {m s}} { set ::ipin($name/$p) $d } else { set ::pin($name/$p) $d } }
  return $name
}
proc get_bd_cells {args} { set n [lindex $args end]; return [expr {[info exists ::cell($n)] ? $n : ""}] }
proc get_bd_pins {args} { set n [lindex $args end]; return [expr {[info exists ::pin($n)] ? $n : ""}] }
proc get_bd_intf_pins {args} { set n [lindex $args end]; return [expr {[info exists ::ipin($n)] ? $n : ""}] }
proc get_bd_ports {args} { set n [lindex $args end]; return [expr {[info exists ::port($n)] ? $n : ""}] }
proc get_bd_addr_spaces {n} { return $n }
proc get_bd_addr_segs {n} {
  lassign [split $n /] c i s
  if {![info exists ::cell($c)] || ![info exists ::segment($::cell($c))] || $::segment($::cell($c)) ne $s} { mock_err "no segment $n" }
  return $n
}
proc create_bd_port {args} {
  lassign [opts $args {}] o name
  set w 1; if {[dict exists $o -from]} { set w [expr {[dict get $o -from] - [dict get $o -to] + 1}] }
  set ::port([lindex $name 0]) [list [dict get $o -dir] $w]
}
proc apply_bd_automation {args} {
  lassign [opts $args {}] o c; set c [lindex $c 0]
  if {[mock_env PRESET 1]} {
    array set ::prop [list $c,CONFIG.PSU__DDRC__BUS_WIDTH "64 Bit" $c,CONFIG.PSU__DDRC__SPEED_BIN DDR4_2400R]
    array set ::cfg [list $c,CONFIG.PSU__USE__M_AXI_GP0 1 $c,CONFIG.PSU__USE__M_AXI_GP1 1 $c,CONFIG.PSU__FPGA_PL0_ENABLE 1]
  }
}
proc driver {e} { return [expr {[info exists ::port($e)] ? [lindex $::port($e) 0] eq "I" : $::pin($e) eq "o"}] }
proc connect_bd_net {args} {
  set id ""
  foreach e $args { if {[info exists ::net($e)]} { set id $::net($e) } }
  if {$id eq ""} { set id n[incr ::nets] }
  foreach e $args { set ::net($e) $id }
  set d {}
  foreach e [array names ::net] { if {$::net($e) eq $id && [driver $e]} { lappend d $e } }
  if {[llength $d] > 1} { mock_err "two drivers on one net: $d" }
}
proc connect_bd_intf_net {a b} {
  foreach e [list $a $b] { if {[info exists ::inet($e)]} { mock_err "$e is connected twice" }; set ::inet($e) 1 }
  if {$::ipin($a) eq $::ipin($b)} { mock_err "$a and $b are both $::ipin($a)" }
}
proc assign_bd_address {args} {
  lassign [opts $args {-force}] o seg
  set base [dict get $o -offset]; set size [dict get $o -range]
  if {[regexp {^(\d+)([KMG])$} $size -> n u]} { set size [expr {$n << [dict get {K 10 M 20 G 30} $u]}] }
  if {$base % $size} { mock_err "$seg: base [format 0x%X $base] is not a multiple of its size" }
  if {$base < 0xA0000000 || $base + $size > 0xB0000000} { mock_err "$seg is outside the HPM0_FPD window" }
  foreach s [array names ::addr] {
    lassign $::addr($s) b z
    if {$base < $b + $z && $b < $base + $size} { mock_err "$seg overlaps $s" }
  }
  set ::addr([lindex $seg 0]) [list $base $size]
}
proc used {p} {   ;# is this pin there, with this configuration?
  lassign [split $p /] c n
  if {[string match *hpm0* $n]} { return [expr {$::cfg($c,CONFIG.PSU__USE__M_AXI_GP0) == 1}] }
  if {[string match *hpm1* $n]} { return [expr {$::cfg($c,CONFIG.PSU__USE__M_AXI_GP1) == 1}] }
  if {$n eq "pl_clk1"} { return [expr {[info exists ::cfg($c,CONFIG.PSU__FPGA_PL1_ENABLE)] && $::cfg($c,CONFIG.PSU__FPGA_PL1_ENABLE) == 1}] }
  if {[string match gpio2* $n]} { return [expr {[info exists ::cfg($c,CONFIG.C_IS_DUAL)] && $::cfg($c,CONFIG.C_IS_DUAL) == 1}] }
  return 1
}
proc validate_bd_design {} {
  foreach p [lsort [array names ::pin]] {
    if {$::pin($p) in {c r} && ![info exists ::net($p)] && [used $p]} { mock_err "open clock or reset pin: $p" }
    if {[info exists ::net($p)] && ![used $p]} { mock_err "$p is not enabled in this configuration" }
  }
  foreach p [array names ::port] { if {![info exists ::net($p)]} { mock_err "port $p is connected to nothing" } }
  foreach c [array names ::cell] {
    if {[info exists ::segment($::cell($c))] && ![info exists ::addr($c/S_AXI/$::segment($::cell($c)))]} { mock_err "$c has no address" }
    if {[info exists ::segment($::cell($c))] && ![info exists ::inet($c/S_AXI)]} { mock_err "$c/S_AXI is open" }
  }
}
proc save_bd_design {} {}
proc make_wrapper {args} {
  set f [open $::folder/../mock_wrapper.txt w]
  foreach p [lsort [array names ::port]] { puts $f "$p [lindex $::port($p) 0] [lindex $::port($p) 1]" }
  foreach s [lsort [array names ::addr]] { puts $f "address $s [lindex $::addr($s) 0] [lindex $::addr($s) 1]" }
  close $f
}

# ---------------------------------------------------------------- IP outside the block design
proc create_ip {args} { lassign [opts $args {}] o r; lappend ::ips [dict get $o -module_name] }
proc get_ips {n} { if {$n ni $::ips} { mock_err "no IP $n" }; return $n }
set ::ips {}

# ---------------------------------------------------------------- runs and reports
proc launch_runs {args} {
  set run [lindex $args 0]; set d $::folder/$::project.runs/$run; file mkdir $d
  set f [open $d/runme.log w]
  for {set i 0} {$i < [mock_env CRITICAL 0]} {incr i} { if {$run eq "impl_1"} { puts $f "CRITICAL WARNING: \[mock 1-1\] made up by the mock" } }
  close $f
  set ::prop($run,PROGRESS) [expr {$run eq [mock_env STOPS none] ? "40%" : "100%"}]
  set ::prop($run,STATUS) [expr {$run eq [mock_env STOPS none] ? "stopped by the mock" : "Complete!"}]
  if {$run eq "impl_1"} {
    set f [open $d/$::prop(sources_1,TOP).bit w]; puts $f bits; close $f
    if {[llength $::ips]} { set f [open $d/$::prop(sources_1,TOP).ltx w]; puts $f probes; close $f }
    set h $::folder/$::project.gen/sources_1/bd/$::bd/hw_handoff; file mkdir $h
    set f [open $h/$::bd.hwh w]; puts $f hwh; close $f
  }
}
proc wait_on_run {r} {}
proc get_runs {r} { return $r }
proc open_run {r} {}
proc report_timing_summary {args} {}
proc report_utilization {args} {}
proc write_hw_platform {args} {}
proc mock_clocks {} { return [mock_env CLOCKS {clk_pl_0 10.000}] }
proc get_clocks {args} { return [dict keys [mock_clocks]] }
proc get_timing_paths {args} { return [expr {"-setup" in $args ? "s" : "h"}] }
set ::prop(s,SLACK) [mock_env WNS 6.120]; set ::prop(h,SLACK) [mock_env WHS 0.021]
proc check_timing {args} { return "checking no_clock ([mock_env NOCLOCK 0])\nchecking unconstrained_internal_endpoints ([mock_env UNCONSTRAINED 0])" }
proc get_cells {args} {
  set f [lindex $args end]
  if {[string match "*RAMB18*" $f]} { return {} }
  if {[string match "*RAMB36*" $f]} { return [lrepeat [mock_env BRAM 0] x] }
  if {[string match "NAME*FD*" $f]} { return [lrepeat [mock_env MINE 87] x] }
  return [lrepeat 400 x]
}

set ::argv0 [lindex $argv 0]
source [lindex $argv 0]
