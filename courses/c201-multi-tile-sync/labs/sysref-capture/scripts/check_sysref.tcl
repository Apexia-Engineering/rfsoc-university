# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Is PL SYSREF captured safely in this build? Written from AMD UG835 and PG269, not run by CI.
#   vivado -mode batch -source check_sysref.tcl -tclargs routed.dcp pl_clk sysref_p

lassign $argv dcp clock port
open_checkpoint $dcp

# A constraint that names a clock or port that does not exist is dropped with a warning, and the
# timing report then says nothing about SYSREF at all. So check the names first.
foreach {what found} [list "clock $clock" [get_clocks -quiet $clock] "port $port" [get_ports -quiet $port]] {
    if {[llength $found] != 1} { error "no $what in this design: the SYSREF constraints did not apply" }
}

report_datasheet -file sysref_datasheet.rpt
foreach type {max min} {
    set path [get_timing_paths -from [get_ports $port] -delay_type $type -max_paths 1]
    if {[llength $path] == 0} { error "no $type path from $port: it has no input delay" }
    puts "$type (max is setup, min is hold): slack [get_property SLACK $path] ns to [get_property ENDPOINT_PIN $path]"
}
