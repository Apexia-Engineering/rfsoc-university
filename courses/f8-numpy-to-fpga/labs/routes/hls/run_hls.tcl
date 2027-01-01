# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# C simulation, synthesis and C/RTL co-simulation of the filter in Vitis HLS.
#   cd courses/f8-numpy-to-fpga/labs/routes/hls
#   vitis-run --mode hls --tcl run_hls.tcl
# Written from UG1399. Not yet run: see the status note on the lesson.

open_component -reset build_smooth3 -flow_target vivado
add_files ../solution/smooth3.cpp -cflags "-I."
add_files -tb tb_smooth3.cpp -cflags "-I."
set_top smooth3
set_part {xczu48dr-ffvg1517-1-e}
create_clock -period "300MHz"
csim_design
csynth_design
cosim_design
exit
