// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_peak_meter: a self-checking testbench that runs unchanged in Icarus and in
// the Vivado simulator, on the RTL and on the synthesized netlist.
// RFSoC University, F6 modules 1 and 3.
`timescale 1ns / 1ps

module tb_peak_meter;

  localparam int WIDTH = 16;
  localparam int N = 16;
  localparam int WINDOWS = 200;

  logic             clk = 1'b0;
  logic             rst = 1'b1;
  logic             valid = 1'b0;
  logic [WIDTH-1:0] x = '0;
  logic [WIDTH-1:0] peak;
  logic             peak_valid;

  // No parameters are set here, because a synthesized netlist has none left.
  peak_meter dut (.*);

  always #1.628 clk = ~clk;  // 307.2 MHz

  // The reference: collect N samples, remember the largest magnitude.
  int expected[$];
  int best = 0;
  int count = 0;
  int checked = 0;
  int errors = 0;

  function automatic int magnitude(input logic [WIDTH-1:0] v);
    int s = int'(signed'(v));
    return s < 0 ? -s : s;
  endfunction

  always @(posedge clk) begin
    if (!rst && valid) begin
      int m;
      m = magnitude(x);
      if (m > best) best = m;
      count++;
      if (count == N) begin
        expected.push_back(best);
        best  = 0;
        count = 0;
      end
    end
  end

  // Check on the falling edge, when every output has settled.
  always @(negedge clk) begin
    if (!rst && peak_valid === 1'b1) begin
      int want;
      want = expected.pop_front();
      checked++;
      if (int'(peak) !== want) begin
        errors++;
        $display("ERROR at %0t: window %0d gave %0d, expected %0d", $time, checked, peak, want);
      end
    end
  end

  initial begin
    // Vivado's gate-level models hold every register in reset for the first 100 ns (UG900).
    #200;
    @(negedge clk) rst = 1'b0;
    repeat (WINDOWS * N * 2) begin
      @(negedge clk);
      valid = ($urandom_range(0, 9) < 7);
      x     = WIDTH'($urandom);
      if ($urandom_range(0, 99) == 0) x = {1'b1, {(WIDTH - 1) {1'b0}}};  // the most negative number
    end
    valid = 1'b0;
    repeat (8) @(negedge clk);
    if (errors == 0 && checked >= WINDOWS) $display("PASS: %0d windows checked", checked);
    else $display("FAIL: %0d errors in %0d windows", errors, checked);
    $finish;
  end

endmodule
