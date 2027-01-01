# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 4: module 3, plus an ILA. Run it with `make test`.
set here [file dirname [file normalize [info script]]]
source $here/../tcl/c120.tcl

c120::project bram_ila
c120::rtl $here/../bram-share/rtl {shared_ram bram_share_top}
c120::rtl $here/../bram-share/solution {conj_worker}
c120::rtl $here/../ila-capture/rtl {bram_share}

# One core, five probes, 1,024 samples. The widths must match the HDL.
create_ip -name ila -vendor xilinx.com -library ip -version [dict get $c120::version ila] -module_name ila_worker
set_property -dict [list \
  CONFIG.C_DATA_DEPTH 1024 CONFIG.C_NUM_OF_PROBES 5 CONFIG.C_INPUT_PIPE_STAGES 1 \
  CONFIG.C_PROBE0_WIDTH 1  CONFIG.C_PROBE1_WIDTH 10 CONFIG.C_PROBE2_WIDTH 32 \
  CONFIG.C_PROBE3_WIDTH 1  CONFIG.C_PROBE4_WIDTH 10] [get_ips ila_worker]

source $here/../bram-share-vivado/system.tcl
if {[c120::setting STOP ""] eq "project"} { return }
c120::build bram_share_top core
