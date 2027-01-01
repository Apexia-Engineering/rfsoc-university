# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 16: collect the facts signoff.py judges. Run with a routed design open:
#   open_checkpoint post_route.dcp
#   set CLOCK clk; set PERIOD 3.255            ;# your main clock, as you meant it
#   source signoff.tcl
# It writes signoff.txt and the full reports next to it. Written from UG835; the
# violation objects' SEVERITY property is worth checking once on your version with
#   report_property [lindex [get_methodology_violations] 0]

proc worst {kind} {
    set p [get_timing_paths -$kind -max_paths 1 -nworst 1]
    if {[llength $p] == 0} { return none }
    return [get_property SLACK [lindex $p 0]]
}

report_timing_summary -file timing_summary.rpt
report_cdc -details -file cdc.rpt
report_methodology -file methodology.rpt
report_exceptions -file exceptions.rpt
report_exceptions -ignored -file exceptions_ignored.rpt
# The timing summary leaves bus skew out. This option raises one critical warning
# when a limit is missed, so count the critical warnings before and after.
set before [get_msg_config -count -severity {CRITICAL WARNING}]
report_bus_skew -warn_on_violation -file bus_skew.rpt
set skewed [expr {[get_msg_config -count -severity {CRITICAL WARNING}] - $before}]
report_clock_interaction -file clock_interaction.rpt

# The same line AMD's own PYNQ build scripts look for.
set f [open timing_summary.rpt r]
set met [string match "*All user specified timing constraints are met.*" [read $f]]
close $f

set out [open signoff.txt w]
puts $out "part [get_property PART [current_design]]"
puts $out "clock_wanted_ns $PERIOD"
puts $out "clock_constrained_ns [get_property PERIOD [get_clocks $CLOCK]]"
puts $out "constraints_met $met"
puts $out "wns [worst setup]"
puts $out "whs [worst hold]"
puts $out "bus_skew_violations $skewed"
foreach c {no_clock unconstrained_internal_endpoints no_input_delay no_output_delay} {
    # UG949 shows the report's form: "There are 15633 register/latch pins with no clock ...".
    # Published reports also have lines such as "There are 4 ports with no output delay but
    # user has a false path constraint". Somebody has thought about those, so leave them out.
    set total 0
    foreach line [split [check_timing -override_defaults $c -return_string] "\n"] {
        if {[string match "* but *" $line]} { continue }
        if {[regexp {There (?:are|is) (\d+)} $line -> n]} { incr total $n }
    }
    puts $out "$c $total"
}
puts $out "cdc_critical [llength [get_cdc_violations -quiet -filter {SEVERITY == Critical}]]"
puts $out "methodology_critical [llength [get_methodology_violations -quiet -filter {SEVERITY == "Critical Warning"}]]"
close $out
puts "wrote signoff.txt: now run python signoff.py signoff.txt"
