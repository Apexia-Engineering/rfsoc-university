// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// avg4 with one bug planted: the accumulator is one bit too narrow for four large samples.

module avg4 (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [11:0] x,
    output logic               out_valid,
    output logic signed [11:0] y
);

  logic signed [12:0] acc;
  logic signed [12:0] total;
  logic [1:0]         count;  // samples accepted in this group

  assign total = acc + 13'(x);

  always_ff @(posedge clk) begin
    out_valid <= 1'b0;
    if (rst) begin
      acc   <= '0;
      count <= '0;
    end else if (in_valid) begin
      count <= count + 2'd1;
      if (count == 2'd3) begin
        y         <= 12'((14'(total) + 14'sd2) >>> 2);
        out_valid <= 1'b1;
        acc       <= '0;
      end else begin
        acc <= total;
      end
    end
  end

endmodule
