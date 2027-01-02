// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// period_meter_view: the lab's period_meter with two of its inner signals brought out,
// for the timing puzzle in F1 module 4.

module period_meter_view (
    input  logic       clk,
    input  logic       rst,
    input  logic       sig,
    output logic       rise,
    output logic [3:0] count,
    output logic       valid
);

  logic [3:0] period;
  period_meter #(.BITS(4)) dut (.clk(clk), .rst(rst), .sig(sig), .period(period), .valid(valid));

  assign rise  = dut.rise;
  assign count = dut.count;

endmodule
