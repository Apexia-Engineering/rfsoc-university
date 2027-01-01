// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gap_line: a delay line that moves only when a sample arrives.
// RFSoC University, F8 module 4. tools/check_waves.py simulates this file to
// prove the answer to the gap timing puzzle.
module gap_line (
  input  logic       clk,
  input  logic       rst,
  input  logic       s_valid,
  input  logic [7:0] s_data,
  output logic       m_valid,
  output logic [7:0] d1,
  output logic [7:0] d2
);

  always_ff @(posedge clk) begin
    if (rst) begin
      d1      <= 0;
      d2      <= 0;
      m_valid <= 0;
    end else begin
      if (s_valid) begin
        d1 <= s_data;
        d2 <= d1;
      end
      m_valid <= s_valid;
    end
  end

endmodule
