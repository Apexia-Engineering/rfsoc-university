// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The board top level of module 5: pl_clk1 measured against the board's own 100 MHz clock.
//   status  bits 23:0 edges of pl_clk1 in 10 ms, bits 31:24 number of updates
module clk_meter_top (
    input logic sys_clk_p,  // 100 MHz from the Si5395, always running
    input logic sys_clk_n
);

  logic sys_clk_in, sys_clk, clk, meas_clk;
  logic [23:0] edges;
  logic [7:0]  updates;

  IBUFDS sys_clk_ibuf (.I(sys_clk_p), .IB(sys_clk_n), .O(sys_clk_in));
  BUFG   sys_clk_bufg (.I(sys_clk_in), .O(sys_clk));

  system_wrapper processor (  // Vivado writes this from the block design
      .clk(clk), .meas_clk(meas_clk), .status({updates, edges})
  );

  clk_meter core (
      .ref_clk(sys_clk), .meas_clk(meas_clk), .bus_clk(clk), .edges(edges), .updates(updates)
  );

endmodule
