// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// word_pack: collect RATIO samples into one wide word, the oldest in the lowest bits.
// RFSoC University, 120 module 9 (your turn).
//
// The input is a converter stream: it cannot wait, so there is no TREADY anywhere.
// A word comes out every RATIO valid samples. Gaps in s_tvalid are allowed.

`default_nettype none

module word_pack #(
  parameter integer WIDTH = 32,
  parameter integer RATIO = 4
) (
  input  wire                   aclk,
  input  wire                   aresetn,
  input  wire [WIDTH-1:0]       s_tdata,
  input  wire                   s_tvalid,
  output reg  [WIDTH*RATIO-1:0] m_tdata,
  output reg                    m_tvalid
);

  reg [7:0] count;
  wire      last = (count == RATIO[7:0] - 8'd1);

  always @(posedge aclk) begin
    if (!aresetn) begin
      count    <= 8'd0;
      m_tvalid <= 1'b0;
    end else begin
      m_tvalid <= s_tvalid & last;
      if (s_tvalid) count <= last ? 8'd0 : count + 8'd1;
    end
  end

  // Your turn. This shift looks natural and is wrong: it leaves the oldest sample on top.
  always @(posedge aclk)
    if (s_tvalid) m_tdata <= {m_tdata[WIDTH*(RATIO-1)-1:0], s_tdata};

endmodule

`default_nettype wire
