# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# A pretend hardware manager for capture.tcl: one chip, one ILA. MOCK_STATE is the state it ends in.
foreach c {open_hw_manager connect_hw_server open_hw_target current_hw_device set_property
           refresh_hw_device run_hw_ila wait_on_hw_ila write_hw_ila_data} {
  proc $c args "puts \"$c \$args\""
}
proc get_hw_targets args { return target }
proc get_hw_devices args { return xczu48dr_0 }
proc get_hw_ilas args { return [expr {$::env(MOCK_STATE) eq "none" ? "" : "hw_ila_1"}] }
proc get_hw_probes args { return core/busy }
proc upload_hw_ila_data args { return data }
proc get_property args { return $::env(MOCK_STATE) }
set script [lindex $argv 0]
set argv   [lrange $argv 1 end]
source $script
