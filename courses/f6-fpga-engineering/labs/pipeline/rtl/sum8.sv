// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sum8: add eight signed samples every clock. RFSoC University, F6 module 4.
// STARTER: correct, but all seven additions sit between two registers.
//
// LATENCY says how many clocks pass from in_valid to out_valid. Keep it true.
module sum8 #(
    parameter int LATENCY = 2
) (
    input  logic                clk,
    input  logic                rst,        // synchronous, resets the valid bits only
    input  logic                in_valid,
    input  logic        [127:0] x,          // eight signed 16-bit samples, x0 in the low bits
    output logic                out_valid,
    output logic signed [ 18:0] sum
);

  logic signed [15:0] a[8];
  logic [LATENCY-1:0] valid_sr;

  // Stage 1: register the inputs.
  always_ff @(posedge clk) begin
    for (int i = 0; i < 8; i++) a[i] <= signed'(x[16*i+:16]);
  end

  // Stage 2: everything else. Split this.
  always_ff @(posedge clk) begin
    sum <= 19'(a[0]) + 19'(a[1]) + 19'(a[2]) + 19'(a[3]) + 19'(a[4]) + 19'(a[5]) + 19'(a[6]) + 19'(a[7]);
  end

  // The valid bit takes the same number of steps as the data.
  always_ff @(posedge clk) begin
    if (rst) valid_sr <= '0;
    else valid_sr <= LATENCY'({valid_sr, in_valid});
  end

  assign out_valid = valid_sr[LATENCY-1];

endmodule
