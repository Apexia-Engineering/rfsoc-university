// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// mini_mac: a multiply-accumulate with one register before the multiplier, one after
// it and one for the sum. first travels with its data. Used by dsp-pipeline.wave.json.
module mini_mac (
    input  logic       clk,
    input  logic       first,
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [7:0] m,
    output logic [9:0] p
);
  logic [3:0] a1, b1;
  logic [1:0] f;

  always_ff @(posedge clk) begin
    a1 <= a;
    b1 <= b;
    m  <= a1 * b1;
    f  <= {f[0], first};
    p  <= f[1] ? 10'(m) : p + 10'(m);
  end
endmodule
