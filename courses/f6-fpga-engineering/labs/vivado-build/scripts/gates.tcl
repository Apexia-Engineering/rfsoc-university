# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 3: write the synthesized netlist for gate-level simulation.
# Run after build.tcl. `make gates` then simulates it with the same testbench.

open_checkpoint post_synth.dcp
write_verilog -force -mode funcsim peak_meter_funcsim.v
puts "wrote peak_meter_funcsim.v"
