// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_dut with AXI4-Stream on both sides. Every sample accepted comes out once, filtered, in
// order, with its TLAST, however often the receiver says "not now".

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

  logic               enable;
  logic               unused_ce;
  logic [LATENCY-1:0] last;

  // Move whenever the output register is free to change: it is empty, or it is being taken now.
  assign enable        = !m_axis_tvalid || m_axis_tready;
  assign s_axis_tready = enable;

  // TLAST takes the same number of steps as the data, and stops with it.
  always_ff @(posedge aclk)
    if (!aresetn)    last <= '0;
    else if (enable) last <= {last[LATENCY-2:0], s_axis_tlast && s_axis_tvalid};
  assign m_axis_tlast = last[LATENCY-1];

  fir_dut u_dut (
    .clk(aclk), .reset(!aresetn), .clk_enable(enable),
    .dataIn(s_axis_tdata), .validIn(s_axis_tvalid),
    .ce_out(unused_ce), .dataOut(m_axis_tdata), .validOut(m_axis_tvalid)
  );

endmodule

`default_nettype wire
