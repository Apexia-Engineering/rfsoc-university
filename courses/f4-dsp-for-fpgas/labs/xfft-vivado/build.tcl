# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 6: generate xfft_0 and run tb_xfft.sv on it in the Vivado simulator.
# Parameter names and values are the ones in PG109, table 4-1. Run from build/,
# where vectors.py has put config.txt and stimulus.txt.

set here  [file dirname [file normalize [info script]]]
set tb    [file join [file dirname $here] xfft tb tb_xfft.sv]
set build [pwd]
set part  [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu48dr-ffvg1517-2-e"}]

create_project -force xfft $build/vivado -part $part

create_ip -name xfft -vendor xilinx.com -library ip -version 9.1 -module_name xfft_0
set_property -dict [list \
  CONFIG.transform_length                                          {256} \
  CONFIG.target_clock_frequency                                    {250} \
  CONFIG.implementation_options                                    {pipelined_streaming_io} \
  CONFIG.data_format                                               {fixed_point} \
  CONFIG.input_width                                               {16} \
  CONFIG.phase_factor_width                                        {16} \
  CONFIG.scaling_options                                           {scaled} \
  CONFIG.rounding_modes                                            {convergent_rounding} \
  CONFIG.output_ordering                                           {natural_order} \
  CONFIG.throttle_scheme                                           {nonrealtime} \
  CONFIG.ovflo                                                     {true} \
  CONFIG.xk_index                                                  {true} \
] [get_ips xfft_0]
generate_target all [get_ips xfft_0]
report_property [get_ips xfft_0] -file $build/xfft_0_properties.txt

add_files -fileset sim_1 -norecurse $tb
set_property top tb_xfft [get_filesets sim_1]
set_property -name {xsim.simulate.runtime} -value {all} -objects [get_filesets sim_1]
update_compile_order -fileset sim_1

# The testbench reads and writes files in the simulator's own folder.
launch_simulation -step compile
set run $build/vivado/xfft.sim/sim_1/behav/xsim
file copy -force $build/config.txt $build/stimulus.txt $run
launch_simulation -step elaborate
launch_simulation -step simulate
close_sim
file copy -force $run/output.txt $build
puts "xfft-vivado: simulation done, output in build/output.txt"
