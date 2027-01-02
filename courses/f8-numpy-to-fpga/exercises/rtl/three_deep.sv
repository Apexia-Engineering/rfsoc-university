// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// three_deep: squares a number and takes three registers to do it, with a valid
// bit that travels beside the data.
// RFSoC University, F8 module 5. tools/check_waves.py simulates this file to
// prove the answer to the latency timing puzzle.
module three_deep (
  input  logic       clk,
  input  logic       rst,
  input  logic       s_valid,
  input  logic [3:0] s_data,
  output logic       m_valid,
  output logic [7:0] m_data
);

  logic [3:0] x1;
  logic [7:0] p2;
  logic       v1, v2;

  always_ff @(posedge clk) begin
    x1     <= s_data;
    p2     <= x1 * x1;
    m_data <= p2;
    if (rst) {m_valid, v2, v1} <= 0;
    else     {m_valid, v2, v1} <= {v2, v1, s_valid};
  end

endmodule
