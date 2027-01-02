# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The smallest hardware design that boots Linux on the RFSoC 4x2: the processing system with the
# board's own settings, and nothing else.
#   vivado -mode batch -source make_xsa.tcl -tclargs <board_files folder>
# The part name comes from Real Digital's board files, which name the -2 speed grade.

set board_files [file normalize [lindex $argv 0]]
if {![file exists $board_files/rfsoc4x2]} {
    error "No rfsoc4x2 folder in '$board_files'. Clone github.com/RealDigitalOrg/RFSoC4x2-BSP and pass its board_files."
}
set_param board.repoPaths [list $board_files]

create_project rfsoc4x2_linux ./vivado -part xczu48dr-ffvg1517-2-e -force
set_property board_part [lindex [get_board_parts *realdigital.org:rfsoc4x2:*] end] [current_project]

create_bd_design linux
set ps [create_bd_cell -type ip -vlnv [lindex [get_ipdefs xilinx.com:ip:zynq_ultra_ps_e:*] end] ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps

# The preset turns on AXI ports to the logic. With no logic there, give their clocks a source.
foreach pin [get_bd_pins -of_objects $ps -filter {DIR == I && TYPE == clk}] {
    if {[llength [get_bd_nets -quiet -of_objects $pin]] == 0} {
        connect_bd_net [get_bd_pins ps/pl_clk0] $pin
    }
}
validate_bd_design
save_bd_design

set wrapper [make_wrapper -files [get_files linux.bd] -top]
add_files -norecurse $wrapper
set_property top linux_wrapper [current_fileset]
# A nearly empty design compresses well: a full bitstream for this chip is 34 MB.
set xdc [open ./compress.xdc w]
puts $xdc {set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]}
close $xdc
add_files -fileset constrs_1 -norecurse ./compress.xdc

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "The build failed. Read vivado/rfsoc4x2_linux.runs/impl_1/runme.log" }

# -fixed: one design for the life of the system. -include_bit: put the bitstream in the XSA.
write_hw_platform -fixed -include_bit -force ./rfsoc4x2_linux.xsa
puts "Wrote [file normalize ./rfsoc4x2_linux.xsa]"
