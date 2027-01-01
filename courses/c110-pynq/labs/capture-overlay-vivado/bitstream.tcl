# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Build the bitstream of the modified base project and name it after the overlay, as PYNQ needs:
# <name>.bit and <name>.hwh side by side. Follows the base design's own build_bitstream.tcl.
#     vivado -mode batch -source bitstream.tcl -tclargs capture

set name [lindex $argv 0]
open_project ./base/base.xpr

set bd [get_files base.bd]
make_wrapper -files $bd -top
add_files -norecurse ./base/base.srcs/sources_1/bd/base/hdl/base_wrapper.v
set_property top base_wrapper [current_fileset]
import_files -fileset constrs_1 -norecurse ./vivado/constraints/base.xdc
update_compile_order -fileset sources_1

set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1]
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {
  puts "$name: FAIL, the run stopped at [get_property STATUS [get_runs impl_1]]"
  exit 1
}

# A bitstream is written even when timing fails, so ask.
open_run impl_1
set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
set whs [get_property SLACK [get_timing_paths -hold  -max_paths 1 -nworst 1]]
puts "$name: worst setup slack $wns ns, worst hold slack $whs ns"
if {$wns < 0 || $whs < 0} {
  puts "$name: FAIL, timing is not met"
  exit 1
}

# Both files from the same build, under the same name.
file copy -force ./base/base.runs/impl_1/base_wrapper.bit $name.bit
file copy -force ./base/base.gen/sources_1/bd/base/hw_handoff/base.hwh $name.hwh
puts "$name: PASS"
