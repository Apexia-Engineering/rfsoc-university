// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// scaler: multiply each sample by a gain, and keep its valid bit and its channel
// number beside it. RFSoC University, F6 module 6.
// Reference answer: the delay beside the core follows the core's own setting.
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

  // One word for everything that travels beside the data: the valid bit, then the channel.
  logic [3:0] side[1:LATENCY];

  initial for (int i = 1; i <= LATENCY; i++) side[i] = '0;

  mult_core #(
      .LATENCY(LATENCY)
  ) core (
      .clk(clk),
      .a  (x),
      .b  (gain),
      .p  (y)
  );

  always_ff @(posedge clk) begin
    side[1] <= {in_valid, in_ch};
    for (int i = 2; i <= LATENCY; i++) side[i] <= side[i-1];
  end

  assign {out_valid, out_ch} = side[LATENCY];

endmodule
