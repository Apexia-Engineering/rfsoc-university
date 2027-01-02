// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Four small registered designs to count by hand before the tool does. RFSoC University, F7 module 2.
// Inputs come straight from ports, so every flip-flop in the count is an output register.

// y = a + b, WIDTH bits
module add_reg #(
    parameter int WIDTH = 32
) (
    input  logic             clk,
    input  logic [WIDTH-1:0] a,
    input  logic [WIDTH-1:0] b,
    output logic [WIDTH-1:0] y
);
  always_ff @(posedge clk) y <= a + b;
endmodule

// y = one of sixteen WIDTH-bit inputs
module mux16_reg #(
    parameter int WIDTH = 8
) (
    input  logic                clk,
    input  logic [16*WIDTH-1:0] d,
    input  logic [3:0]          sel,
    output logic [WIDTH-1:0]    y
);
  always_ff @(posedge clk) y <= d[sel*WIDTH+:WIDTH];
endmodule

// eq = (a == b)
module equal_reg #(
    parameter int WIDTH = 32
) (
    input  logic             clk,
    input  logic [WIDTH-1:0] a,
    input  logic [WIDTH-1:0] b,
    output logic             eq
);
  always_ff @(posedge clk) eq <= (a == b);
endmodule

// a free-running counter with a synchronous reset
module count_reg #(
    parameter int WIDTH = 32
) (
    input  logic             clk,
    input  logic             rst,
    output logic [WIDTH-1:0] q
);
  always_ff @(posedge clk)
    if (rst) q <= '0;
    else q <= q + 1'b1;
endmodule
