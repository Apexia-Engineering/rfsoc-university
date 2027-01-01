// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A stand-in for the block design: a clock, a reset, and registers the test can write and read.
`timescale 1ns / 1ps
module system_wrapper (
    output logic        clk,
    output logic        resetn,
    output logic [31:0] ctrl,
    input  logic [31:0] status
);
  initial begin
    clk = 1'b0;
    forever #5 clk = ~clk;
  end
  initial begin
    resetn = 1'b0;
    ctrl   = 32'h0000FF05;
    #52 resetn = 1'b1;
    #428 if (status[7:0] !== 8'hA3) $fatal(1, "the switches and buttons did not reach the status register");
    #20 ctrl = 32'h0000000F;
  end
endmodule
