# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 3: the processor and the logic share a memory. Run it with `make test`.
set here [file dirname [file normalize [info script]]]
source $here/../tcl/c120.tcl

c120::project bram_share
c120::rtl $here/../bram-share/rtl {shared_ram bram_share bram_share_top}
c120::rtl $here/../bram-share/[c120::setting SRC solution] {conj_worker}

source $here/system.tcl
if {[c120::setting STOP ""] eq "project"} { return }
c120::build bram_share_top core
