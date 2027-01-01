// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The top level of module 3. It has no pins: everything it does, the processor sees.
module bram_share_top;

  logic        clk, resetn, bram_en;
  logic [31:0] ctrl, status, bram_wdata, bram_rdata;
  logic [3:0]  bram_we;
  logic [12:0] bram_addr;

  system_wrapper processor (  // Vivado writes this from the block design
      .clk(clk), .resetn(resetn), .ctrl(ctrl), .status(status), .bram_en(bram_en), .bram_we(bram_we),
      .bram_addr(bram_addr), .bram_wdata(bram_wdata), .bram_rdata(bram_rdata)
  );

  bram_share core (
      .clk(clk), .resetn(resetn), .ctrl(ctrl), .status(status), .bram_en(bram_en), .bram_we(bram_we),
      .bram_addr(bram_addr), .bram_wdata(bram_wdata), .bram_rdata(bram_rdata)
  );

endmodule
