// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// scaler: multiply each sample by a gain, and keep its valid bit and its channel
// number beside it. RFSoC University, F6 module 6.
// STARTER: right for the core as it was first configured, and for no other.
module scaler #(
    parameter int LATENCY = 3  // the latency the core is configured with
) (
    input  logic        clk,
    input  logic        in_valid,
    input  logic [ 2:0] in_ch,
    input  logic [15:0] x,
    input  logic [15:0] gain,
    output logic        out_valid,
    output logic [ 2:0] out_ch,
    output logic [31:0] y
);

  logic v1 = 1'b0, v2 = 1'b0;
  logic [2:0] ch1, ch2;

  mult_core #(
      .LATENCY(LATENCY)
  ) core (
      .clk(clk),
      .a  (x),
      .b  (gain),
      .p  (y)
  );

  always_ff @(posedge clk) begin
    v1        <= in_valid;
    ch1       <= in_ch;
    v2        <= v1;
    ch2       <= ch1;
    out_valid <= v2;
    out_ch    <= ch2;
  end

endmodule
