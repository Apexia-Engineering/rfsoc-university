# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 1: the smallest project with a processor in it. Run it with `make test`.
set here [file dirname [file normalize [info script]]]
source $here/../tcl/c120.tcl

c120::project first_build
c120::rtl $here/../first-build/rtl {first_build first_build_top}
c120::xdc $here/first_build.xdc

create_bd_design system

# The board preset switches on two AXI ports to the logic. This design uses neither, and a port that
# is on needs a clock, so both go off.
c120::ps ps PSU__USE__M_AXI_GP0 0 PSU__USE__M_AXI_GP1 0
c120::cell proc_sys_reset reset

c120::port O clk 1 clk
c120::port O resetn 1 rst
c120::wire ps/pl_clk0 reset/slowest_sync_clk clk
c120::wire ps/pl_resetn0 reset/ext_reset_in
c120::wire reset/peripheral_aresetn resetn

c120::close_bd
if {[c120::setting STOP ""] eq "project"} { return }
c120::build first_build_top core
