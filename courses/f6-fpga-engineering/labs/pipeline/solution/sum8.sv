// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sum8: add eight signed samples every clock. RFSoC University, F6 module 4.
// Reference answer: a tree of adders with a register after every layer.
//
// LATENCY says how many clocks pass from in_valid to out_valid. Keep it true.
module sum8 #(
    parameter int LATENCY = 4
) (
    input  logic                clk,
    input  logic                rst,        // synchronous, resets the valid bits only
    input  logic                in_valid,
    input  logic        [127:0] x,          // eight signed 16-bit samples, x0 in the low bits
    output logic                out_valid,
    output logic signed [ 18:0] sum
);

  logic signed [15:0] a[8];
  logic signed [16:0] b[4];
  logic signed [17:0] c[2];
  logic [LATENCY-1:0] valid_sr;

  always_ff @(posedge clk) begin
    for (int i = 0; i < 8; i++) a[i] <= signed'(x[16*i+:16]);      // stage 1: inputs
    for (int i = 0; i < 4; i++) b[i] <= 17'(a[2*i]) + 17'(a[2*i+1]);  // stage 2: four sums
    for (int i = 0; i < 2; i++) c[i] <= 18'(b[2*i]) + 18'(b[2*i+1]);  // stage 3: two sums
    sum <= 19'(c[0]) + 19'(c[1]);                                  // stage 4: the result
  end

  // The valid bit takes the same number of steps as the data.
  always_ff @(posedge clk) begin
    if (rst) valid_sr <= '0;
    else valid_sr <= LATENCY'({valid_sr, in_valid});
  end

  assign out_valid = valid_sr[LATENCY-1];

endmodule
