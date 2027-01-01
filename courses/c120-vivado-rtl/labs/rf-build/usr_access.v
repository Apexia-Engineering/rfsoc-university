// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// usr_access: the 32-bit word that write_bitstream puts in the configuration logic.
// With BITSTREAM.CONFIG.USR_ACCESS set to TIMESTAMP it is the time the bitstream was made,
// so it changes with every build without touching the netlist.
// Only Vivado knows the primitive, which is why this is the one file no open tool has read.

module usr_access (
  output wire [31:0] stamp
);

  USR_ACCESSE2 u_access (
    .CFGCLK(),
    .DATA(stamp),
    .DATAVALID()
  );

endmodule
