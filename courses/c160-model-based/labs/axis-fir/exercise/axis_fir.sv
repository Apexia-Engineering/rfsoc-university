// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_dut with AXI4-Stream on both sides. Every sample accepted comes out once, filtered, in
// order, with its TLAST, however often the receiver says "not now".
//
// It works while the receiver is always ready, except for TLAST. Make it work when it is not.

`default_nettype none

module axis_fir #(
  parameter int LATENCY = 5                        // of fir_dut, in enabled clocks
) (
  input  wire logic        aclk,
  input  wire logic        aresetn,                // synchronous, active low
  input  wire logic [15:0] s_axis_tdata,
  input  wire logic        s_axis_tvalid,
  input  wire logic        s_axis_tlast,
  output logic             s_axis_tready,
  output logic [15:0]      m_axis_tdata,
  output logic             m_axis_tvalid,
  output logic             m_axis_tlast,
  input  wire logic        m_axis_tready
);

  logic enable;
  logic unused_ce;

  // Your turn: when may the filter move, and when must it freeze? The generated filter stops every
  // register while clk_enable is low, so one enable is all you need.
  assign enable        = 1'b1;
  assign s_axis_tready = 1'b1;

  // Your turn: TLAST has to leave with the sample it came in with, LATENCY enabled clocks later.
  assign m_axis_tlast = s_axis_tlast;

  fir_dut u_dut (
    .clk(aclk), .reset(!aresetn), .clk_enable(enable),
    .dataIn(s_axis_tdata), .validIn(s_axis_tvalid),
    .ce_out(unused_ce), .dataOut(m_axis_tdata), .validOut(m_axis_tvalid)
  );

endmodule

`default_nettype wire
