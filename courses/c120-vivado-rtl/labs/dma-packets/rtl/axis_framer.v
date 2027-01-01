// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axis_framer: cut an endless stream into packets by adding TLAST.
// RFSoC University, 120 module 7 (your turn).
//
//   beats   packet length, 1 to 65536. Write beats - 1, so that 16 bits are enough
//
// TLAST is high together with the last beat of each packet. Data, TVALID and TREADY
// pass straight through, so this adds no latency and no bubbles.

`default_nettype none

module axis_framer #(
  parameter integer WIDTH = 128
) (
  input  wire             aclk,
  input  wire             aresetn,
  input  wire [15:0]      beats_minus_1,

  input  wire [WIDTH-1:0] s_axis_tdata,
  input  wire             s_axis_tvalid,
  output wire             s_axis_tready,

  output wire [WIDTH-1:0] m_axis_tdata,
  output wire             m_axis_tvalid,
  input  wire             m_axis_tready,
  output wire             m_axis_tlast
);

  reg [15:0] count;                    // beats of this packet already handed over

  assign m_axis_tdata  = s_axis_tdata;
  assign m_axis_tvalid = s_axis_tvalid;
  assign s_axis_tready = m_axis_tready;

  // Your turn. This version has two bugs, and both are common:
  //   1. it counts clocks with TVALID high, also while the far side is not ready
  //   2. TLAST comes one beat late
  assign m_axis_tlast = (count == beats_minus_1 + 16'd1);

  always @(posedge aclk) begin
    if (!aresetn)
      count <= 16'd0;
    else if (m_axis_tvalid)
      count <= m_axis_tlast ? 16'd0 : count + 16'd1;
  end

endmodule

`default_nettype wire
