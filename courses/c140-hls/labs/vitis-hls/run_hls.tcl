# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The same steps as the configuration files, as a Tcl script, for the kernel in $::env(K).
#   K=energy vitis-run --mode hls --tcl run_hls.tcl
# Run `make sources K=energy` first. Commands: UG1399, HLS Tcl Commands.
set k $::env(K)
array set bench {energy tb_energy.cpp gain tb_gain.cpp remove_mean tb_mean.cpp}

open_component -reset ${k}_tcl
add_files build/$k/$k.cpp
add_files -tb build/$k/$bench($k) -cflags "-Wno-unknown-pragmas"
set_top $k
set_part xczu48dr-ffvg1517-2-e
create_clock -period 3.255

csim_design
csynth_design
cosim_design
exit
