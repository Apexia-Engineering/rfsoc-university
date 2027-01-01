// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// dsp48_mac: p = RND + sum of (a + d) * b, from the sample marked first to the
// one marked last. Every register matches one inside a DSP48E2, so synthesis can
// put the whole block in one slice. RFSoC University, F4 module 2 (reference answer).
module dsp48_mac #(
    parameter int RND = 0          // added once per sum: a rounding constant
) (
    input  logic               clk,
    input  logic signed [26:0] a,
    input  logic signed [26:0] d,
    input  logic signed [17:0] b,
    input  logic               first,
    input  logic               last,
    output logic signed [47:0] p,
    output logic               done  // p holds a finished sum
);
  logic signed [26:0] a1, d1, ad;
  logic signed [17:0] b1, b2;
  logic signed [44:0] m;
  logic [2:0] first_q = '0;
  logic [3:0] last_q = '0;

  always_ff @(posedge clk) begin
    a1 <= a;                                  // AREG = 1
    d1 <= d;                                  // DREG = 1
    ad <= a1 + d1;                            // ADREG = 1: 27 bits, and it wraps
    b1 <= b;                                  // BREG = 2: one for AREG, one for ADREG
    b2 <= b1;
    m  <= ad * b2;                            // MREG = 1
    first_q <= {first_q[1:0], first};         // arrives with its product in m
    last_q  <= {last_q[2:0], last};           // arrives with its sum in p
    p <= 48'(m) + (first_q[2] ? 48'(signed'(RND)) : p);  // PREG = 1
  end

  assign done = last_q[3];
endmodule
