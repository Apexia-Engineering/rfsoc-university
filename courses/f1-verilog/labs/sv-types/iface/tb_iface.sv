// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Drives burst_stats_if through the interface. Runs on Verilator: the course's Icarus Verilog
// does not accept an interface as a port.

module tb_iface;

  import capture_pkg::*;

  logic   clk = 1'b0;
  logic   rst = 1'b1;
  logic   out_valid;
  stats_t out_stats;
  int     reports = 0;

  always #5 clk = ~clk;

  beat_if s (.clk);
  burst_stats_if dut (.in(s), .rst, .out_valid, .out_stats);

  task automatic send(input channel_t ch, input int sample, input logic last);
    s.valid = 1'b1;
    s.beat  = '{last: last, overrange: 1'b0, channel: ch, sample: SAMPLE_W'(sample)};
    @(negedge clk);
    s.valid = 1'b0;
  endtask

  always @(negedge clk) begin
    if (out_valid) begin
      reports++;
      $display("%s: %0d samples, peak %0d", out_stats.channel.name(), out_stats.count, out_stats.peak);
      if (out_stats.channel !== RX_C || out_stats.count !== 3 || out_stats.peak !== 32768)
        $fatal(1, "FAIL: expected RX_C, 3 samples, peak 32768");
    end
  end

  initial begin
    s.valid = 1'b0;
    repeat (2) @(negedge clk);
    rst = 1'b0;
    send(RX_C, 120, 1'b0);
    send(RX_C, -32768, 1'b0);
    send(RX_C, 7, 1'b1);
    repeat (2) @(negedge clk);
    if (reports != 1) $fatal(1, "FAIL: %0d reports, expected 1", reports);
    $display("PASS");
    $finish;
  end

endmodule
