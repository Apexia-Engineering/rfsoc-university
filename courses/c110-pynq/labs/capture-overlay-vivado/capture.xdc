# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The packetizer's control and status words cross between the 100 MHz register clock and the
# converter's 307.2 MHz clock. The start bit goes through a synchronizer, and software holds the
# length still long before the start bit changes, so neither needs a timing relationship.
set_false_path -through [get_pins -hierarchical -filter {NAME =~ */capture/iq_packetizer/control[*]}]
set_false_path -through [get_pins -hierarchical -filter {NAME =~ */capture/iq_packetizer/status[*]}]
