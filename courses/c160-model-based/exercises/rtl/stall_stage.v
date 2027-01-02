// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// One register with an AXI4-Stream handshake, stalled the way HDL Coder stalls a whole design:
// a single enable, high when the output is empty or is being taken.
`default_nettype none
module stall_stage (
  input  wire       clk,
  input  wire       rst,
  input  wire [3:0] s_data,
  input  wire       s_valid,
  output wire       s_ready,
  output reg  [3:0] m_data,
  output reg        m_valid,
  input  wire       m_ready
);
  wire enable = !m_valid || m_ready;
  assign s_ready = enable;
  always @(posedge clk)
    if (rst) begin
      m_valid <= 1'b0;
      m_data  <= 4'd0;
    end else if (enable) begin
      m_valid <= s_valid;
      m_data  <= s_data;
    end
endmodule
`default_nettype wire
