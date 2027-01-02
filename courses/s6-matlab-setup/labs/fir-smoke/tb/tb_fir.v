// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Feeds x.txt to fir_core and writes one line for every validOut. It works for any latency,
// because it counts valid outputs and never clocks. Some clocks carry no sample, on purpose.
//   vvp tb_fir.vvp +x=vectors/x.txt +y=build/y_rtl.txt

`timescale 1ns/1ps
`default_nettype none

module tb_fir;
  reg                clk = 1'b0;
  reg                reset = 1'b1;
  reg  signed [15:0] x = 16'sd0;
  reg                validIn = 1'b0;
  wire               ce_out;
  wire signed [15:0] y;
  wire               validOut;

  reg [1023:0] xname, yname;
  integer fx, fy, got, value, sent, received, idle, gap;

  fir_core dut (
    .clk(clk), .reset(reset), .clk_enable(1'b1), .x(x), .validIn(validIn),
    .ce_out(ce_out), .y(y), .validOut(validOut)
  );

  always #5 clk = ~clk;

  // Inputs change on the falling edge and outputs are read there, half a clock from the edge
  // the design uses.
  always @(negedge clk)
    if (!reset && validOut) begin
      $fdisplay(fy, "%0d", y);
      received = received + 1;
    end

  initial begin
    if (!$value$plusargs("x=%s", xname)) xname = "vectors/x.txt";
    if (!$value$plusargs("y=%s", yname)) yname = "build/y_rtl.txt";
    fx = $fopen(xname, "r");
    fy = $fopen(yname, "w");
    if (fx == 0 || fy == 0) begin
      $display("cannot open the vector files");
      $finish(0);
    end
    sent = 0;
    received = 0;
    gap = 7;
    repeat (4) @(negedge clk);
    reset = 1'b0;
    got = $fscanf(fx, "%d", value);
    while (got == 1) begin
      @(negedge clk);
      if (sent % gap == gap - 1 && validIn) validIn = 1'b0;     // one empty clock in every eight
      else begin
        x = value[15:0];
        validIn = 1'b1;
        sent = sent + 1;
        got = $fscanf(fx, "%d", value);
      end
    end
    @(negedge clk);
    validIn = 1'b0;
    idle = 0;
    while (idle < 64) begin                 // enough for any latency up to 64 clocks
      @(negedge clk);
      idle = idle + 1;
    end
    $fclose(fy);
    $display("%0d samples in, %0d samples out", sent, received);
    $finish(0);
  end
endmodule

`default_nettype wire
