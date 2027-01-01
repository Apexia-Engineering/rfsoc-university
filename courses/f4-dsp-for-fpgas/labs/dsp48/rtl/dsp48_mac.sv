// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// dsp48_mac: p = RND + sum of (a + d) * b, from the sample marked first to the
// one marked last. RFSoC University, F4 module 2.
//
// The arithmetic is right and every width is right, but the answers are wrong:
// two paths are not as long as the path they meet. Draw the pipeline, count the
// registers on each path, and add what is missing. a, d, b, first and last all
// enter in the same clock, and p must be ready four clocks later.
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
  logic signed [17:0] b1;
  logic signed [44:0] m;
  logic [1:0] first_q = '0;
  logic [3:0] last_q = '0;

  always_ff @(posedge clk) begin
    a1 <= a;                                  // AREG = 1
    d1 <= d;                                  // DREG = 1
    ad <= a1 + d1;                            // ADREG = 1: 27 bits, and it wraps
    b1 <= b;
    m  <= ad * b1;                            // MREG = 1
    first_q <= {first_q[0], first};
    last_q  <= {last_q[2:0], last};
    p <= 48'(m) + (first_q[1] ? 48'(signed'(RND)) : p);  // PREG = 1
  end

  assign done = last_q[3];
endmodule
